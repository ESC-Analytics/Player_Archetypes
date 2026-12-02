import pandas as pd
import pytest
import yaml

from archetypes.cli import main
from archetypes.config import ConfigError, DEFAULT_CONFIG, load_config
from archetypes.io import check_columns, prepare
from archetypes.scoring import score_all, score_archetype


def test_config_loads_24_archetypes(cfg):
    assert len(cfg.archetypes) == 24
    for a in cfg.archetypes:
        assert abs(sum(a.weights.values()) - 1) < 1e-9


def test_bad_weights_rejected(tmp_path):
    raw = yaml.safe_load(DEFAULT_CONFIG.read_text())
    raw["archetypes"]["Striker"]["Target"]["pillars"]["Aerial"]["Head goals per 90"] = 0.5
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(raw))
    with pytest.raises(ConfigError, match="Striker / Target"):
        load_config(p)


def test_missing_column_reported(cfg, fake_export):
    with pytest.raises(KeyError, match="xG per 90"):
        check_columns(fake_export.drop(columns="xG per 90"), cfg)


def test_prepare_adds_derived_and_club(cfg, fake_export):
    df = prepare(fake_export, cfg)
    assert {"GK aerial duels per 90", "Short distribution share", "Club"} <= set(df.columns)
    assert set(df["Club"]) == {"Season FC", "Current FC"}


def test_scores_bounded_and_sorted(cfg, fake_export):
    df = prepare(fake_export, cfg)
    for arch in cfg.archetypes:
        r = score_archetype(df, cfg, arch)
        assert r["Archetype score"].between(0, 100).all()
        assert r["Archetype score"].is_monotonic_decreasing
        assert (r["Minutes played"] >= cfg.settings["min_minutes"]).all()


def test_invert_flips_direction(cfg, fake_export):
    df = prepare(fake_export, cfg)
    df["Short distribution share"] = 0.8  # hold the other Low-risk metric constant
    pool = df[df["Primary position"] == "GK"]
    fewest = pool.loc[pool["Exits per 90"].idxmin(), "Player"]
    most = pool.loc[pool["Exits per 90"].idxmax(), "Player"]

    cautious = score_archetype(df, cfg, cfg.get("Goalkeeper", "Cautious"), min_minutes=0).set_index("Player")
    # Cautious rewards FEWER exits
    assert cautious.loc[fewest, "Low-risk"] > cautious.loc[most, "Low-risk"]


def test_score_all_shape(cfg, fake_export):
    df = prepare(fake_export, cfg)
    res = score_all({"A": df, "B": df}, cfg, top_n=3)
    assert len(res) <= 24 * 2 * 3
    assert set(res["League"]) == {"A", "B"}


def test_cli_end_to_end(tmp_path, fake_export):
    f = tmp_path / "Test_League_25-26.csv"
    fake_export.to_csv(f, index=False)
    main(["run", str(f), "--out", str(tmp_path / "out"), "--top-n", "5"])
    out = pd.read_csv(tmp_path / "out" / "archetype_top5.csv")
    assert set(out["League"]) == {"Test League 25-26"}
    assert (tmp_path / "out" / "archetype_top5.txt").exists()
