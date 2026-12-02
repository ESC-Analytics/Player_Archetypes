# Wyscout Player Archetypes

Config-driven scoring of players against **24 tactical archetypes** (Sweeping GK, Ball Playing CB,
Attacking WB, Inside Forward, Fox in the Box, …) using any **Wyscout season export**.

Each archetype is defined in a single YAML file as **pillars → metrics → weights**. The engine
turns every metric into a percentile within the player's position pool, combines them with the
weights, and returns a ranked list with pillar sub-scores, so you can see *why* a player ranks
where he does.

> **No data is included.** Wyscout exports are licensed. Put your own files in `data/raw/`
> (that folder is git-ignored).

---

## Repository structure

```
wyscout-archetypes/
├── config/
│   └── archetypes.yaml        # ← the framework: pools, archetypes, pillars, weights, inversions
├── data/
│   ├── raw/                   # your Wyscout exports (git-ignored)
│   └── processed/
├── notebooks/
│   └── 01_archetype_top5.ipynb   # exploration notebook built on the package
├── outputs/                   # generated CSV / TXT / MD rankings (git-ignored)
├── src/archetypes/
│   ├── config.py              # load + validate YAML (weights sum to 1, pools exist, …)
│   ├── io.py                  # read CSV/XLSX, add derived columns, column checks
│   ├── scoring.py             # percentile → weighted archetype score + pillar scores
│   ├── report.py              # league-by-rank tables, text and markdown export
│   └── cli.py                 # `archetypes run | validate | list`
├── tests/                     # pytest on synthetic data, no Wyscout files needed
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Install

```bash
git clone https://github.com/mackannovic/wyscout-archetypes.git
cd wyscout-archetypes
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Usage

### 1. Check the config (and optionally your files)

```bash
archetypes validate
archetypes validate data/raw/*.csv      # reports any missing Wyscout columns per file
archetypes list                         # archetypes, pillar weights, inverted metrics
```

### 2. Score one or more seasons

```bash
# league name is taken from the filename: Premier_League_25-26.csv -> "Premier League 25-26"
archetypes run data/raw/*.csv

# or label files explicitly
archetypes run "Premier League=data/raw/EPL.csv" "League of Ireland=data/raw/LOI_2026.xlsx"

# options
archetypes run data/raw/*.csv --top-n 10 --min-minutes 1200 --out outputs/2025-26
archetypes run data/raw/*.csv --top-n 0          # full ranking, not just the top N
archetypes run data/raw/*.csv --pooled           # one cross-league pool instead of per-league
archetypes --config config/my_variant.yaml run data/raw/*.csv
```

Each run writes three files to `--out` (default `outputs/`):

| File | Contents |
|---|---|
| `archetype_top5.csv` | Long format: Position, Archetype, League, Rank, Player, Club, Age, Minutes, Archetype score, pillar sub-scores, Pool size. UTF-8 with BOM so Excel shows accents correctly. |
| `archetype_top5.txt` | Plain-text summary per archetype, one line per league |
| `archetype_top5.md` | One Rank × League table per archetype |

### 3. From Python / a notebook

```python
from archetypes import load_config, load_season, score_archetype, score_all

cfg = load_config()                                   # or load_config("config/my_variant.yaml")
df  = load_season("data/raw/Serie_A_25-26.csv", cfg)

score_archetype(df, cfg, cfg.get("Centre Back", "Ball Playing")).head(10)
score_all({"Serie A": df}, cfg, top_n=5)
```

## Method

For each dataset (league/season) and each archetype:

1. **Position pool:** players whose Wyscout `Primary position` is in the archetype's pool and who
   have at least `min_minutes` (default 900).
2. **Percentiles:** each metric is ranked 0–100 **within that pool**.
3. **Inversion:** metrics listed under `invert` (lower is better, e.g. *Fouls per 90* for a Holding
   DM, *Exits per 90* for a Cautious GK) are flipped to `100 − percentile`.
4. **Missing values** get the pool median (50) so they neither reward nor penalise.
5. **Archetype score** = Σ (percentile × weight). Weights sum to 1, so the score runs 0–100.
6. **Pillar sub-scores** = the pillar's metrics re-weighted to sum to 1 (also 0–100).

A score of 90 means "top 10 % of *this league's* pool for this role", not a Big Five ranking.
Use `--pooled` for cross-league comparison. It's best combined with a league-strength adjustment,
because per-90 volumes vary with league style.

## Editing the framework

Everything lives in `config/archetypes.yaml`:

```yaml
archetypes:
  Full Back:
    Attacking WB:
      invert: []                       # metrics where lower is better
      pillars:
        Penetration: {Progressive runs per 90: .12, Touches in box per 90: .12, ...}
        Delivery:    {xA per 90: .14, Deep completed crosses per 90: .10, ...}
        Threat:      {xG per 90: .10, Successful attacking actions per 90: .10}
```

- Metric names must match Wyscout column headers exactly. Quote names that contain `,` or `%`.
- Each archetype's weights must sum to **1.0**. Loading fails with a clear message if they don't.
- **Derived columns** (`derived_columns:`) support `alias` (rename) and `ratio` (numerator /
  denominator). Shipped examples: `GK aerial duels per 90` (Wyscout's duplicate
  `Aerial duels per 90.1` header) and `Short distribution share`.
- **Position pools** map Wyscout codes to pools. Judgement calls in the default config:
  - LAMF/RAMF count as wingers.
  - Three-at-the-back codes join their natural pools.
  - Wing-backs sit with full-backs.

To trial alternative weightings, copy the file and pass `--config`.

## Tests

```bash
pytest
```

The tests build synthetic Wyscout-shaped data from the config, so they run without any licensed files.
They check weight validation, missing-column errors, derived columns, score bounds, inversion
direction and an end-to-end CLI run.

## Caveats

- Players are pooled by **primary position only**. A CM who often plays DM appears only in the CM pool.
- Archetypes within a position share metrics, so the same player can top several of them.
- Percentiles are relative to the pool, so small pools (e.g. GKs above 900 minutes) give coarse scores.
