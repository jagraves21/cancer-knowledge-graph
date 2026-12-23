#!/usr/bin/env python3
"""Write Parquet files of NIH projects, their papers, clinical studies, and patents.

--in is a directory filled by fetch.py, or a site to read from (NIH's,
or a mirror started by serve.py). A site is first copied, or sampled
with --rate, into a temporary directory inside --out, which is deleted
afterwards.

The output directory gets projects.parquet (one row per award per
fiscal year: costs, institutes, organization, PIs, spending categories),
project_publications.parquet (PMID and core project number),
clinical_studies.parquet (ClinicalTrials.gov ID and core project
number), patents.parquet (patent number and core project number), and
build.json, which summarises the build.

Examples:

	uv run sources/reporter/scripts/build.py --in data/reporter/raw --out data/reporter/build

	# Straight from NIH, 10% of projects from FY2015 on:
	uv run sources/reporter/scripts/build.py --in https://reporter.nih.gov/ \
		--out data/reporter/build-quick --rate 0.1 --first-year 2015
"""

import argparse
import logging
import sys
import tempfile
from pathlib import Path

import duckdb
from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.progress import TqdmProgress

from ckg_reporter.builder import build
from ckg_reporter.download import ExporterClient, SampleMismatchError, fetch_mirror
from ckg_reporter.sample.files import UnexpectedFileError


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", required=True, help="Directory from fetch.py, or a site URL.")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")
	parser.add_argument("--first-year", type=int, help="With a URL: skip files whose years all come before this one.")
	parser.add_argument("--last-year", type=int, help="With a URL: skip files whose years all come after this one.")
	parser.add_argument("--rate", type=float, help="With a URL: keep this fraction of projects, from 0 to 1.")
	parser.add_argument("--salt", default="", help="With a URL: salt for the project hash.")

	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	is_url = args.source.startswith(("http://", "https://"))

	if not is_url and (args.rate is not None or args.first_year or args.last_year):
		sys.exit("Error: --rate, --first-year and --last-year apply to a URL; a directory is built as fetched")

	progress = TqdmProgress(disable=args.no_progress)

	try:
		if is_url:
			args.out.mkdir(parents=True, exist_ok=True)

			with tempfile.TemporaryDirectory(prefix=".fetch-", dir=args.out) as copy:
				fetch_mirror(
					ExporterClient(args.source, HTTPTransport(timeout=300)),
					copy,
					first_year=args.first_year,
					last_year=args.last_year,
					rate=args.rate,
					salt=args.salt,
					progress=progress,
				)
				result = build(copy, args.out, progress=progress)
		else:
			result = build(Path(args.source), args.out, progress=progress)
	except (OSError, ValueError, HTTPError, UnexpectedFileError, SampleMismatchError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	years = f"FY{result.min_fiscal_year} to FY{result.max_fiscal_year}"
	print(
		f"{result.projects:,} project rows ({years}), {result.project_publications:,} paper links, "
		f"{result.clinical_studies:,} clinical study links, and {result.patents:,} patent links in {args.out}."
	)


if __name__ == "__main__":
	main()
