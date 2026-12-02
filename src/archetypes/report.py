"""Human-readable views of the long results table."""
from __future__ import annotations

import pandas as pd


def archetype_table(results: pd.DataFrame, position: str, archetype: str,
                    league_order: list[str] | None = None, player_col: str = "Player") -> pd.DataFrame:
    """Rank x League grid; each cell is 'Player (Club) · score'."""
    sub = results[(results["Position"] == position) & (results["Archetype"] == archetype)]
    league_order = league_order or list(dict.fromkeys(sub["League"]))
    cell = sub[player_col] + " (" + sub["Club"].astype(str) + ") · " + sub["Archetype score"].map("{:.1f}".format)
    wide = sub.assign(Cell=cell).pivot(index="Rank", columns="League", values="Cell")[league_order]
    pools = sub.groupby("League")["Pool size"].first()
    wide.columns = [f"{lg} (n={pools[lg]})" for lg in league_order]
    return wide


def to_text(results: pd.DataFrame, player_col: str = "Player") -> str:
    leagues = list(dict.fromkeys(results["League"]))
    width = max(len(lg) for lg in leagues) + 2
    lines = []
    for (position, archetype), sub in results.groupby(["Position", "Archetype"], sort=False):
        lines.append(f"\n{position.upper()} — {archetype}")
        for lg in leagues:
            s = sub[sub["League"] == lg]
            names = ", ".join(f"{p} ({c}, {v:.1f})" for p, c, v in zip(s[player_col], s["Club"], s["Archetype score"]))
            lines.append(f"  {lg:<{width}}{names}")
    return "\n".join(lines).lstrip("\n") + "\n"


def to_markdown(results: pd.DataFrame, player_col: str = "Player") -> str:
    parts = []
    for (position, archetype), _ in results.groupby(["Position", "Archetype"], sort=False):
        parts.append(f"### {position} — {archetype}\n")
        parts.append(archetype_table(results, position, archetype, player_col=player_col).to_markdown())
        parts.append("")
    return "\n".join(parts)
