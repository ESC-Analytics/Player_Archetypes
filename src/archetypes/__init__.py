"""Wyscout player-archetype scoring."""
from .config import Archetype, Config, load_config
from .io import load_season, prepare
from .scoring import score_all, score_archetype

__all__ = ["Archetype", "Config", "load_config", "load_season", "prepare", "score_all", "score_archetype"]
__version__ = "0.1.0"
