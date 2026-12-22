#!/usr/bin/env python3
"""Copy or sample NIH ExPORTER's project files, link tables, clinical studies, and patents into a local directory.

Each file lands at <out>/files/{DocType}/{file name}, with a manifest.json
at the root, so serve.py can stand in for RePORTER afterwards. Re-running
continues where the last run stopped, adds new files, and fetches again
any file NIH has rebuilt since.

Examples:

	# Every project file and link table, and the clinical studies and patents, whole (about 1.3 GB):
	uv run sources/reporter/scripts/fetch.py --out data/reporter/raw

	# A 10% sample of projects; link tables, clinical studies, and patents stay whole:
	uv run sources/reporter/scripts/fetch.py --out data/reporter/sample10 --rate 0.1

	# A 1% sample of FY2020 onward, from a local mirror instead of NIH:
	uv run sources/reporter/scripts/fetch.py --out data/reporter/sample1 --rate 0.01 \
		--first-year 2020 --base-url http://127.0.0.1:8002/
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.progress import TqdmProgress

from ckg_reporter.download import BASE_URL, GROUPS, ExporterClient, SampleMismatchError, fetch_mirror
from ckg_reporter.sample.files import UnexpectedFileError


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory standing for RePORTER's site.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"Site to copy from (default {BASE_URL}).")
	parser.add_argument(
		"--group",
		choices=GROUPS,
		action="append",
		help="Fetch only this file group; repeat for more than one (default all).",
	)
	parser.add_argument("--first-year", type=int, help="Skip files whose years all come before this one.")
	parser.add_argument("--last-year", type=int, help="Skip files whose years all come after this one.")
	parser.add_argument("--rate", type=float, help="Keep this fraction of projects, from 0 to 1 (default: whole files).")
	parser.add_argument("--salt", default="", help="Salt for the project hash; another salt gives another sample.")
	parser.add_argument("--overwrite", action="store_true", help="Fetch files again even if already present.")

	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	client = ExporterClient(args.base_url, HTTPTransport(timeout=300))

	try:
		result = fetch_mirror(
			client,
			args.out,
			groups=tuple(args.group or GROUPS),
			first_year=args.first_year,
			last_year=args.last_year,
			rate=args.rate,
			salt=args.salt,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, UnexpectedFileError, SampleMismatchError, ValueError) as error:
		sys.exit(f"Error: {error}")

	print(
		f"Wrote {len(result.written)} files ({len(result.updated)} rebuilt by NIH since the last run), "
		f"skipped {len(result.skipped)} already present, in {args.out}"
	)


if __name__ == "__main__":
	main()
