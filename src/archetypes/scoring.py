"""Percentile-based archetype scoring.

Pool -> per-metric percentile (0-100) -> invert 'lower is better' -> weighted sum.
Pillar sub-scores are the pillar's metrics re-weighted to sum to 1, so each is 0-100.
"""
from __future__ import annotations

import pandas as pd

from .config import Archetype, Config


def position_pool(df: pd.DataFrame, cfg: Config, position: str, min_minutes: int | None = None) -> pd.DataFrame:
    c = cfg.columns
    min_minutes = cfg.settings["min_minutes"] if min_minutes is None else min_minutes
    mask = df[c["position"]].isin(cfg.position_pools[position]) & (df[c["minutes"]] >= min_minutes)
    return df[mask].copy()


def score_archetype(df: pd.DataFrame, cfg: Config, arch: Archetype, min_minutes: int | None = None) -> pd.DataFrame:
    """Return the full pool ranked by archetype score, with pillar sub-scores."""
    c = cfg.columns
    weights = pd.Series(arch.weights)
    pool = position_pool(df, cfg, arch.position, min_minutes)

    pct = pool[arch.metrics].rank(pct=True) * 100
    for m in arch.invert:
        pct[m] = 100 - pct[m]
    pct = pct.fillna(cfg.settings.get("missing_percentile", 50))

    pool["Archetype score"] = (pct * weights).sum(axis=1)
    for pillar, cols in arch.pillars.items():
        w = pd.Series(cols)
        pool[pillar] = (pct[list(cols)] * (w / w.sum())).sum(axis=1)

    out = [c["player"], "Club", c["position"], c["age"], c["minutes"], "Archetype score", *arch.pillars]
    ranked = pool.sort_values("Archetype score", ascending=False)[out].reset_index(drop=True)
    ranked.insert(0, "Rank", range(1, len(ranked) + 1))
    ranked["Pool size"] = len(ranked)
    return ranked.round(1)


def score_all(datasets: dict[str, pd.DataFrame], cfg: Config, top_n: int | None = None,
              min_minutes: int | None = None) -> pd.DataFrame:
    """Every dataset x every archetype -> top N, long format."""
    top_n = cfg.settings["top_n"] if top_n is None else top_n
    frames = []
    for league, df in datasets.items():
        for arch in cfg.archetypes:
            top = score_archetype(df, cfg, arch, min_minutes)
            if top_n:
                top = top.head(top_n)
            top.insert(0, "League", league)
            top.insert(0, "Archetype", arch.name)
            top.insert(0, "Position", arch.position)
            frames.append(top)
    return pd.concat(frames, ignore_index=True)
