"""Command-line entry point.

    archetypes run data/raw/*.csv
    archetypes run "La Liga=data/raw/La_Liga_25-26.csv" --top-n 10 --pooled
    archetypes validate --config config/archetypes.yaml
    archetypes list
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from .config import DEFAULT_CONFIG, load_config
from .io import league_name_from_path, load_season
from .report import to_markdown, to_text
from .scoring import score_all


def _parse_inputs(items: list[str]) -> dict[str, Path]:
    """Accept 'path' or 'Label=path'."""
    out = {}
    for item in items:
        label, _, path = item.rpartition("=") if "=" in item else ("", "", item)
        path = Path(path)
        if not path.exists():
            sys.exit(f"File not found: {path}")
        out[label or league_name_from_path(path)] = path
    return out


def cmd_run(args) -> None:
    cfg = load_config(args.config)
    inputs = _parse_inputs(args.files)
    data = {lg: load_season(p, cfg) for lg, p in inputs.items()}

    if args.pooled:
        data = {"Pooled": pd.concat(data.values(), ignore_index=True)}

    results = score_all(data, cfg, top_n=args.top_n, min_minutes=args.min_minutes)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = args.name or ("pooled_" if args.pooled else "") + "archetype_top" + str(args.top_n or cfg.settings["top_n"])
    player = cfg.columns["player"]

    csv = out / f"{stem}.csv"
    results.to_csv(csv, index=False, encoding="utf-8-sig")  # BOM so Excel shows accents
    (out / f"{stem}.txt").write_text(to_text(results, player), encoding="utf-8")
    try:
        (out / f"{stem}.md").write_text(to_markdown(results, player), encoding="utf-8")
    except ImportError:
        pass  # markdown export needs `tabulate`

    print(f"Scored {len(cfg.archetypes)} archetypes × {len(data)} dataset(s) -> {len(results)} rows")
    print(f"Wrote {csv} (+ .txt / .md)")


def cmd_validate(args) -> None:
    cfg = load_config(args.config)
    print(f"Config OK: {len(cfg.archetypes)} archetypes across {len(cfg.position_pools)} position pools; "
          f"all weights sum to 1.0")
    for item in args.files or []:
        path = Path(item.rpartition("=")[2])
        cols = set(pd.read_csv(path, nrows=0).columns) if path.suffix == ".csv" else set(pd.read_excel(path, nrows=0).columns)
        missing = cfg.required_raw_columns - cols
        status = "OK" if not missing else f"MISSING {sorted(missing)}"
        print(f"  {path.name}: {status}")


def cmd_list(args) -> None:
    cfg = load_config(args.config)
    for a in cfg.archetypes:
        pillars = " · ".join(f"{p} {sum(m.values()):.2f}" for p, m in a.pillars.items())
        inv = f"  [↓ {', '.join(a.invert)}]" if a.invert else ""
        print(f"{a.position:<22} {a.name:<16} {pillars}{inv}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="archetypes", description="Score Wyscout season exports against player archetypes.")
    p.add_argument("--config", default=DEFAULT_CONFIG, help="Archetype YAML (default: config/archetypes.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Score one or more season exports")
    r.add_argument("files", nargs="+", help="CSV/XLSX exports, optionally 'Label=path'")
    r.add_argument("--out", default="outputs", help="Output folder")
    r.add_argument("--top-n", type=int, default=None, help="Top N per archetype (0 = full ranking)")
    r.add_argument("--min-minutes", type=int, default=None, help="Override minutes threshold")
    r.add_argument("--pooled", action="store_true", help="Rank all files as one pool (cross-league)")
    r.add_argument("--name", help="Output file stem")
    r.set_defaults(func=cmd_run)

    v = sub.add_parser("validate", help="Check config, and optionally that exports have the needed columns")
    v.add_argument("files", nargs="*")
    v.set_defaults(func=cmd_validate)

    l = sub.add_parser("list", help="List archetypes and pillar weights")
    l.set_defaults(func=cmd_list)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
