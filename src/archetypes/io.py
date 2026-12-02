"""Read Wyscout season exports and add the engineered columns from config."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import Config


def league_name_from_path(path: str | Path) -> str:
    """'Premier_League_25-26.csv' -> 'Premier League 25-26'."""
    return Path(path).stem.replace("_", " ")


def read_export(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    return pd.read_csv(path)


def prepare(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Add derived columns and a unified `Club` column."""
    extra = {}
    for name, spec in cfg.derived_columns.items():
        if "alias" in spec:
            extra[name] = df[spec["alias"]]
        else:
            num, den = spec["ratio"]
            extra[name] = df[num] / df[den].where(df[den] > 0)

    club_cols = cfg.columns["club"]
    club_cols = club_cols if isinstance(club_cols, list) else [club_cols]
    club = pd.Series(pd.NA, index=df.index, dtype="object")
    for c in club_cols:
        if c in df.columns:
            club = club.fillna(df[c])
    extra["Club"] = club

    return pd.concat([df.drop(columns=[c for c in extra if c in df.columns]), pd.DataFrame(extra)], axis=1)


def check_columns(df: pd.DataFrame, cfg: Config, label: str = "export") -> None:
    missing = cfg.required_raw_columns - set(df.columns)
    if missing:
        raise KeyError(f"{label} is missing {len(missing)} required column(s): {sorted(missing)}")


def load_season(path: str | Path, cfg: Config) -> pd.DataFrame:
    df = read_export(path)
    check_columns(df, cfg, label=Path(path).name)
    return prepare(df, cfg)
