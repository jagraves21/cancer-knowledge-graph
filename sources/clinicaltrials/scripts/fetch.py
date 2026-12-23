#!/usr/bin/env python3
"""Copy or sample ClinicalTrials.gov's studies into a local directory.

The trials land in <out>/ctg-studies.json.zip, one JSON file per trial,
with a manifest.json beside it, so serve.py can stand in for the site
afterwards. Running it again downloads only when the site has newer
data, which it has once a day.

Examples:

	# Every trial (2.8 GB):
	uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/raw

	# Only the trials first posted in 2024:
	uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/2024 --first-year 2024 --last-year 2024

	# A 1% sample, from a local mirror instead of the site:
	uv run sources/clinicaltrials/scripts/fetch.py --out data/clinicaltrials/sample1 --rate 0.01 \
		--base-url http://127.0.0.1:8004/
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_clinicaltrials.download import BASE_URL, DataChangedError, TrialsClient, fetch_mirror


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory standing for ClinicalTrials.gov.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"Site to copy from (default {BASE_URL}).")
	parser.add_argument("--first-year", type=int, help="Only trials first posted in this year or later.")
	parser.add_argument("--last-year", type=int, help="Only trials first posted in this year or earlier.")
	parser.add_argument("--rate", type=float, help="Keep this fraction of trials, from 0 to 1 (default: all).")
	parser.add_argument("--salt", default="", help="Salt for the NCT ID hash; another salt gives another sample.")
	parser.add_argument("--overwrite", action="store_true", help="Download even if the data has not changed.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	try:
		result = fetch_mirror(
			TrialsClient(args.base_url),
			args.out,
			first_year=args.first_year,
			last_year=args.last_year,
			rate=args.rate,
			salt=args.salt,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, DataChangedError, ValueError) as error:
		sys.exit(f"Error: {error}")

	action = "Wrote" if result.written else "Already up to date:"
	print(f"{action} {result.trials:,} trials, with data from {result.data_timestamp}, in {args.out}")


if __name__ == "__main__":
	main()
