#!/usr/bin/env python3
"""Pull PubMed records created or modified in a date range through E-utilities.

Use it for the days after the newest bulk update file. The result is one
.xml.gz in <out>/recent/, recorded in <out>/manifest.json, which the
build treats like a newer update file. Use the same --rate and --salt as
the mirror in <out>.

Example:

	uv run sources/pubmed/scripts/fetch_recent.py --out data/pubmed/raw --since 2026-12-22
"""

import argparse
import logging
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from ckg_utils.http import HTTPError
from ckg_utils.progress import TqdmProgress

from ckg_pubmed.download import EUTILS_URL, EutilsClient, EutilsError, SampleMismatchError, fetch_recent


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local PubMed directory (as given to fetch.py).")
	parser.add_argument("--since", type=date.fromisoformat, required=True, help="First day, YYYY-MM-DD.")
	parser.add_argument("--until", type=date.fromisoformat, help="Last day, YYYY-MM-DD (default today, UTC).")
	parser.add_argument("--rate", type=float, help="Keep this fraction of PMIDs, as for the mirror.")
	parser.add_argument("--salt", default="", help="Salt for the PMID hash, as for the mirror.")
	parser.add_argument("--api-key", help="NCBI API key (allows 10 requests a second instead of 3).")
	parser.add_argument("--email", help="Contact email to send to NCBI.")
	parser.add_argument("--base-url", default=EUTILS_URL, help=f"E-utilities root (default {EUTILS_URL}).")

	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	client = EutilsClient(args.base_url, api_key=args.api_key, email=args.email)
	until = args.until or datetime.now(timezone.utc).date()

	try:
		path = fetch_recent(
			client,
			args.out,
			args.since,
			until,
			rate=args.rate,
			salt=args.salt,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, EutilsError, SampleMismatchError, ValueError) as error:
		sys.exit(f"Error: {error}")

	print(f"Wrote {path}" if path else "Nothing changed in that range")


if __name__ == "__main__":
	main()
