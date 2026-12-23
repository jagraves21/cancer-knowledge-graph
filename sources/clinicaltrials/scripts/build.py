#!/usr/bin/env python3
"""Write Parquet tables of clinical trials, their MeSH terms, treatments, papers, and grants.

--in is a directory filled by fetch.py, or a site to read from
(ClinicalTrials.gov, or a mirror started by serve.py). A site is first
copied, or sampled with --rate, or searched for certain years, into a
temporary directory inside --out, which is deleted afterwards.

The output directory gets trials.parquet (one row per trial),
trial_mesh.parquet, trial_interventions.parquet,
trial_publications.parquet, trial_grants.parquet, and build.json, which
summarises the build.

Examples:

	uv run sources/clinicaltrials/scripts/build.py --in data/clinicaltrials/raw --out data/clinicaltrials/build

	# Straight from the site, the trials first posted in 2024:
	uv run sources/clinicaltrials/scripts/build.py --in https://clinicaltrials.gov/ \
		--out data/clinicaltrials/build-quick --first-year 2024 --last-year 2024
"""

import argparse
import logging
import os
import sys
import tempfile
from pathlib import Path

import duckdb
from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_clinicaltrials.builder import build
from ckg_clinicaltrials.download import DataChangedError, TrialsClient, fetch_mirror


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", required=True, help="Directory from fetch.py, or a site URL.")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")
	parser.add_argument("--first-year", type=int, help="With a URL: only trials first posted in this year or later.")
	parser.add_argument("--last-year", type=int, help="With a URL: only trials first posted in this year or earlier.")
	parser.add_argument("--rate", type=float, help="With a URL: keep this fraction of trials, from 0 to 1.")
	parser.add_argument("--salt", default="", help="With a URL: salt for the NCT ID hash.")
	parser.add_argument(
		"--workers",
		type=int,
		default=min(4, os.cpu_count() or 1),
		help="Processes for reading trials (default: up to 4).",
	)
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	is_url = args.source.startswith(("http://", "https://"))
	selects = args.rate is not None or args.first_year is not None or args.last_year is not None

	if not is_url and selects:
		sys.exit("Error: --rate, --first-year and --last-year apply to a URL; a directory is built as fetched")

	progress = TqdmProgress(disable=args.no_progress)

	try:
		if is_url:
			args.out.mkdir(parents=True, exist_ok=True)

			with tempfile.TemporaryDirectory(prefix=".fetch-", dir=args.out) as copy:
				fetch_mirror(
					TrialsClient(args.source),
					copy,
					first_year=args.first_year,
					last_year=args.last_year,
					rate=args.rate,
					salt=args.salt,
					progress=progress,
				)
				result = build(copy, args.out, workers=args.workers, progress=progress)
		else:
			result = build(Path(args.source), args.out, workers=args.workers, progress=progress)
	except (OSError, ValueError, HTTPError, DataChangedError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	print(
		f"{result.trials:,} trials, {result.trial_mesh:,} MeSH terms, {result.trial_interventions:,} treatments, "
		f"{result.trial_publications:,} paper links, and {result.trial_grants:,} grant links in {args.out}. "
		f"{len(result.invalid):,} trials left out."
	)


if __name__ == "__main__":
	main()
