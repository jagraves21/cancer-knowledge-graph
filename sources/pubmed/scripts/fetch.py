#!/usr/bin/env python3
"""Copy or sample PubMed's bulk files into a local mirror directory.

The directory gets the same layout as /pubmed/ on NCBI (baseline/,
updatefiles/, .md5 sidecars, index.html pages) and a manifest.json.
Re-running continues where the last run stopped.

Examples:

	# Everything, whole files:
	uv run sources/pubmed/scripts/fetch.py --out data/pubmed/raw

	# A 10% sample, streamed so full files never touch the disk:
	uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample10 --rate 0.1

	# Fill a 1% sample from a local mirror instead of NCBI:
	uv run sources/pubmed/scripts/fetch.py --out data/pubmed/sample1 --rate 0.01 \
		--base-url http://127.0.0.1:8002/pubmed/
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.download import DownloadError
from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.progress import TqdmProgress

from ckg_pubmed.download import (
	BASE_URL,
	DIRECTORIES,
	BulkClient,
	SampleMismatchError,
	fetch_mirror,
)


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory standing for the PubMed root.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"PubMed root to copy from (default {BASE_URL}).")
	parser.add_argument(
		"--directory",
		choices=DIRECTORIES,
		action="append",
		help="Fetch only this directory; repeat for both (default both).",
	)
	parser.add_argument("--limit", type=int, help="At most this many data files per directory.")
	parser.add_argument("--rate", type=float, help="Keep this fraction of PMIDs, from 0 to 1 (default: whole files).")
	parser.add_argument("--salt", default="", help="Salt for the PMID hash; another salt gives another sample.")
	parser.add_argument("--no-extras", action="store_true", help="Skip README.txt and _stats.html files.")
	parser.add_argument("--overwrite", action="store_true", help="Fetch files again even if already present.")

	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	client = BulkClient(args.base_url, HTTPTransport(timeout=120))

	try:
		result = fetch_mirror(
			client,
			args.out,
			directories=tuple(args.directory or DIRECTORIES),
			limit=args.limit,
			rate=args.rate,
			salt=args.salt,
			extras=not args.no_extras,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, DownloadError, SampleMismatchError, ValueError) as error:
		sys.exit(f"Error: {error}")

	print(f"Wrote {len(result.written)} files, skipped {len(result.skipped)} already present, in {args.out}")


if __name__ == "__main__":
	main()
