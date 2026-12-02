"""Synthetic Wyscout-shaped data — no real exports needed to run the tests."""
import numpy as np
import pandas as pd
import pytest

from archetypes.config import load_config


@pytest.fixture(scope="session")
def cfg():
    return load_config()


@pytest.fixture
def fake_export(cfg):
    rng = np.random.default_rng(0)
    codes = [code for pool in cfg.position_pools.values() for code in pool]
    n = 400
    df = pd.DataFrame({c: rng.random(n) * 10 for c in cfg.required_raw_columns})
    df["Player"] = [f"Player {i}" for i in range(n)]
    df["Primary position"] = rng.choice(codes, n)
    df["Minutes played"] = rng.integers(100, 3400, n)
    df["Age"] = rng.integers(17, 37, n)
    df["Team"] = "Current FC"
    df["Team within selected timeframe"] = np.where(rng.random(n) < 0.2, None, "Season FC")
    return df
