#!/usr/bin/env python3
"""Write Parquet tables of the FDA's drug applications, products, and submissions.

--in is a directory filled by fetch.py, or the FDA's site. The site's
ZIP is first copied into a temporary directory inside --out, which is
deleted afterwards.

The output directory gets applications.parquet, products.parquet,
submissions.parquet, and build.json, which summarises the build.

Examples:

	uv run sources/drugsfda/scripts/build.py --in data/drugsfda/raw --out data/drugsfda/build

	# Straight from the FDA, keeping no copy:
	uv run sources/drugsfda/scripts/build.py --in https://www.fda.gov/ --out data/drugsfda/build
"""

import argparse
import logging
import sys
import tempfile
from pathlib import Path

import duckdb
from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_drugsfda.builder import build
from ckg_drugsfda.download import DrugsClient, fetch


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", required=True, help="Directory from fetch.py, or the FDA's URL.")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
	progress = TqdmProgress(disable=args.no_progress)

	try:
		if args.source.startswith(("http://", "https://")):
			args.out.mkdir(parents=True, exist_ok=True)

			with tempfile.TemporaryDirectory(prefix=".fetch-", dir=args.out) as copy:
				fetch(DrugsClient(args.source), copy, progress=progress)
				result = build(copy, args.out, progress=progress)
		else:
			result = build(Path(args.source), args.out, progress=progress)
	except (OSError, ValueError, HTTPError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	print(
		f"{result.applications:,} applications, {result.products:,} products, and "
		f"{result.submissions:,} submissions in {args.out}. {len(result.invalid):,} lines left out."
	)


if __name__ == "__main__":
	main()
