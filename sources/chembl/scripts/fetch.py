#!/usr/bin/env python3
"""Copy ChEMBL's approved drugs, what they are approved for, and what they act on into a local directory.

The records land in <out>/<release>/, in small pages, with a
manifest.json in <out>. A download that stops can be run again: it
fetches only the pages that are missing. Once a release is complete,
running it again does nothing until ChEMBL has a newer one. A directory
filled before this script copied targets gets only those.

Example:

	uv run sources/chembl/scripts/fetch.py --out data/chembl/raw
"""

import argparse
import logging
import sys
from functools import partial
from pathlib import Path

from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_chembl.download import BASE_URL, ChemblClient, IncompleteError, fetch


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory for the records.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"Web services to copy from (default {BASE_URL}).")
	parser.add_argument("--workers", type=int, default=4, help="Pages to ask for at once (default 4).")
	parser.add_argument("--overwrite", action="store_true", help="Download every page again.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	try:
		result = fetch(
			partial(ChemblClient, args.base_url),
			args.out,
			workers=args.workers,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, IncompleteError, OSError, ValueError) as error:
		sys.exit(f"Error: {error}\nThe pages already fetched are kept; run the same command to go on.")

	action = "Wrote" if result.written else "Already up to date:"
	print(
		f"{action} {result.records['molecule']:,} drugs, {result.records['drug_indication']:,} indications, "
		f"{result.records['mechanism']:,} mechanisms, and {result.records['target']:,} targets from {result.release} in {args.out}"
	)


if __name__ == "__main__":
	main()
