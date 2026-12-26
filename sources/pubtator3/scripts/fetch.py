#!/usr/bin/env python3
"""Copy PubTator3's relations and genes, and NCBI's list of human genes, into a local directory.

The files land in <out>/ as NCBI serves them, about 1 GB in all, with a
manifest.json beside them. Running it again downloads only the files
NCBI has newer versions of. PubTator3's change about once a month, and
the small list of human genes changes most days.

Example:

	uv run sources/pubtator3/scripts/fetch.py --out data/pubtator3/raw
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_pubtator3.download import BASE_URL, PubTatorClient, UnexpectedFileError, fetch


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory for the files.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"Site to copy from (default {BASE_URL}).")
	parser.add_argument("--overwrite", action="store_true", help="Download even files that have not changed.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	try:
		result = fetch(
			PubTatorClient(args.base_url),
			args.out,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, UnexpectedFileError, OSError) as error:
		sys.exit(f"Error: {error}\nThe files already fetched are kept; run the same command to go on.")

	print(
		f"Wrote {len(result.written)} files; {len(result.unchanged)} were already up to date. "
		f"{result.size / 1e6:,.0f} MB in {args.out}"
	)


if __name__ == "__main__":
	main()
