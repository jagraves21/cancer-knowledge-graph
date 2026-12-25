#!/usr/bin/env python3
"""Copy the Drugs@FDA data files into a local directory.

The FDA's ZIP lands in <out>/drugsatfda.zip, with a manifest.json beside
it. Running it again downloads only when the FDA has a newer ZIP, which
it writes on weekday mornings.

Example:

	uv run sources/drugsfda/scripts/fetch.py --out data/drugsfda/raw
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_drugsfda.download import BASE_URL, DrugsClient, UnexpectedFileError, fetch


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory for the ZIP.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"Site to copy from (default {BASE_URL}).")
	parser.add_argument("--overwrite", action="store_true", help="Download even if the ZIP has not changed.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	try:
		result = fetch(
			DrugsClient(args.base_url),
			args.out,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, UnexpectedFileError, OSError) as error:
		sys.exit(f"Error: {error}")

	action = "Wrote" if result.written else "Already up to date:"
	print(f"{action} {result.size / 1e6:.1f} MB, written by the FDA at {result.last_modified}, in {args.out}")


if __name__ == "__main__":
	main()
