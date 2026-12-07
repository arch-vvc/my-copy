"""python -m engine run <csv> [--map mapping.json] [--yes] [--no-trial]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import adapter, pipeline


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="engine")
    ap.add_argument("command", choices=["run", "propose"])
    ap.add_argument("csv")
    ap.add_argument("--map", help="JSON file of {role: column}")
    ap.add_argument("--yes", action="store_true", help="accept the proposed mapping")
    ap.add_argument("--no-trial", action="store_true", help="skip the vaccine trial")
    ap.add_argument("--out", default="output/engine")
    ap.add_argument("--bank", help="memory.json from another dataset, replayed as a strain")
    args = ap.parse_args(argv)
    try:
        df = adapter.read_csv(args.csv)
        mapping = json.loads(Path(args.map).read_text()) if args.map else adapter.propose(df)
        print("Column mapping:")
        for role, column in adapter.columns_of(mapping).items():
            print(f"  {role:<15} {column}")
        if args.command == "propose":
            return 0
        confirmed = args.yes or args.map or (sys.stdin.isatty() and input("Use this mapping? [y/N] ").strip() == "y")
        if not confirmed:
            print("Not confirmed. Pass --yes, or --map with your own mapping.")
            return 2
        out = Path(args.out) / Path(args.csv).stem
        report = pipeline.run(df, mapping, out, source=str(args.csv), trial_on=not args.no_trial,
                              bank_from=args.bank)
    except (adapter.AdapterError, json.JSONDecodeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    for name, r in report["stages"].items():
        print(f"  {r['phase']:<9} {name:<20} {r['status']:<8} {r.get('reason', '')}")
    if "certificate" in report:
        print("Verdict:", report["certificate"]["verdict"])
    print(f"Report: {out / 'report.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
