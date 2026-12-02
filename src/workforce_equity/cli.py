"""Command-line entry point: python run_pipeline.py [--refresh] [--input FILE] [--year YYYY]."""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from . import analysis, clean, config, ingest, report


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(description="NYC government workforce demographics & pay equity analysis")
    ap.add_argument("--refresh", action="store_true", help="re-download data from NYC Open Data")
    ap.add_argument("--input", type=Path, help="use a local CSV (API or portal export) instead of the API")
    ap.add_argument("--year", type=int, help="data year to analyze (default: latest)")
    ap.add_argument("--out", type=Path, default=config.OUTPUT_DIR, help="output folder")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")

    raw = pd.read_csv(args.input, dtype=str) if args.input else ingest.load(refresh=args.refresh)
    df = clean.clean(raw)
    res = analysis.run(df, args.year)
    paths = report.write_all(res, df, args.out)
    print("\nDone. Outputs:")
    for k, p in paths.items():
        print(f"  {k:10s} {p}")
    return paths


if __name__ == "__main__":
    main()
