"""Load and validate the archetype YAML config."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "archetypes.yaml"


@dataclass(frozen=True)
class Archetype:
    position: str
    name: str
    pillars: dict[str, dict[str, float]]
    invert: tuple[str, ...] = ()

    @property
    def weights(self) -> dict[str, float]:
        return {m: w for p in self.pillars.values() for m, w in p.items()}

    @property
    def metrics(self) -> list[str]:
        return list(self.weights)


@dataclass
class Config:
    settings: dict
    columns: dict
    derived_columns: dict
    position_pools: dict[str, list[str]]
    archetypes: list[Archetype] = field(default_factory=list)

    @property
    def required_metrics(self) -> set[str]:
        return {m for a in self.archetypes for m in a.metrics}

    @property
    def required_raw_columns(self) -> set[str]:
        """Columns that must exist in a Wyscout export (before derivation)."""
        derived = set(self.derived_columns)
        raw = self.required_metrics - derived
        for spec in self.derived_columns.values():
            raw |= {spec["alias"]} if "alias" in spec else set(spec["ratio"])
        club = self.columns["club"]
        club = club if isinstance(club, list) else [club]
        raw |= {self.columns[k] for k in ("player", "position", "minutes", "age")}
        raw.add(club[-1])  # last fallback must exist
        return raw

    def get(self, position: str, name: str) -> Archetype:
        for a in self.archetypes:
            if a.position == position and a.name == name:
                return a
        raise KeyError(f"No archetype {position!r} / {name!r} in config")


class ConfigError(ValueError):
    pass


def load_config(path: str | Path = DEFAULT_CONFIG, tol: float = 1e-6) -> Config:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for key in ("settings", "columns", "position_pools", "archetypes"):
        if key not in raw:
            raise ConfigError(f"Config missing top-level key: {key}")

    cfg = Config(
        settings=raw["settings"],
        columns=raw["columns"],
        derived_columns=raw.get("derived_columns") or {},
        position_pools=raw["position_pools"],
    )

    for name, spec in cfg.derived_columns.items():
        if not ({"alias", "ratio"} & set(spec)):
            raise ConfigError(f"Derived column {name!r} needs 'alias' or 'ratio'")
        if "ratio" in spec and len(spec["ratio"]) != 2:
            raise ConfigError(f"Derived column {name!r}: ratio needs [numerator, denominator]")

    for position, archs in raw["archetypes"].items():
        if position not in cfg.position_pools:
            raise ConfigError(f"Position {position!r} has archetypes but no position pool")
        for name, spec in archs.items():
            pillars = {p: {str(m): float(w) for m, w in ms.items()} for p, ms in spec["pillars"].items()}
            arch = Archetype(position, name, pillars, tuple(spec.get("invert") or ()))
            total = sum(arch.weights.values())
            if abs(total - 1) > tol:
                raise ConfigError(f"{position} / {name}: weights sum to {total:.4f}, expected 1.0")
            stray = set(arch.invert) - set(arch.metrics)
            if stray:
                raise ConfigError(f"{position} / {name}: invert lists unused metrics {stray}")
            cfg.archetypes.append(arch)
    return cfg
