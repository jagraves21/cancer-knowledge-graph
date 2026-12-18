#!/usr/bin/env python3
"""Pull the newest fiscal years' NIH projects from the RePORTER API into a local directory.

ExPORTER has no file for a fiscal year until months after it ends. This
writes each newer year's projects, from the API, as one more project
file in the directory (files/APIPRJ/), sampled with the directory's rate
and salt, so build.py includes them. By default it pulls every year
after the newest ExPORTER project file in the directory, through the
current one. Run it again to refresh the pulls; once
NIH publishes a year's file, fetch.py adds it and the build uses that
instead.

Examples:

	# The years ExPORTER does not have yet, into a whole copy:
	uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw

	# One given year:
	uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/raw --fiscal-year 2026

	# Into a 10% sample:
	uv run sources/reporter/scripts/fetch_recent.py --out data/reporter/sample10 --rate 0.1
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_reporter.download import API_URL, ApiClient, SampleMismatchError, TooManyResultsError, fetch_recent


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory (as given to fetch.py).")
	parser.add_argument(
		"--fiscal-year",
		type=int,
		action="append",
		help="Fiscal year to pull; repeat for several (default: those after the newest ExPORTER file).",
	)
	parser.add_argument("--rate", type=float, help="As for the directory: keep this fraction of projects.")
	parser.add_argument("--salt", default="", help="As for the directory: salt for the project hash.")
	parser.add_argument("--base-url", default=API_URL, help=f"RePORTER API root (default {API_URL}).")

	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	try:
		results = fetch_recent(
			ApiClient(args.base_url),
			args.out,
			fiscal_years=args.fiscal_year,
			rate=args.rate,
			salt=args.salt,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, SampleMismatchError, TooManyResultsError, ValueError) as error:
		sys.exit(f"Error: {error}")

	for result in results:
		print(f"FY{result.fiscal_year}: kept {result.kept_projects:,} of {result.projects:,} projects, in {args.out}")


if __name__ == "__main__":
	main()
