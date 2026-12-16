#!/usr/bin/env python3
"""Download NLM's MeSH descriptor file (desc{year}.gz) into a local MESH_FILES directory.

The file lands at <out>/xmlmesh/desc{year}.gz, the same path as on NLM's
site, so serve.py can stand in for NLM afterwards.

Examples:

	# The newest MeSH year NLM lists:
	uv run sources/mesh/scripts/fetch.py --out data/mesh/raw

	# A given year, from a local mirror:
	uv run sources/mesh/scripts/fetch.py --out data/mesh/copy --year 2027 \
		--base-url http://127.0.0.1:8001/projects/mesh/MESH_FILES/
"""

import argparse
import logging
import sys
from pathlib import Path

from ckg_utils.download import DownloadError
from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.progress import TqdmProgress

from ckg_mesh.download import BASE_URL, MeshClient, fetch_descriptors


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--out", type=Path, required=True, help="Local directory standing for MESH_FILES.")
	parser.add_argument("--base-url", default=BASE_URL, help=f"MESH_FILES root to copy from (default {BASE_URL}).")
	parser.add_argument("--year", type=int, help="MeSH year (default: the newest one listed).")
	parser.add_argument("--overwrite", action="store_true", help="Download again even if the file is present.")

	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

	client = MeshClient(args.base_url, HTTPTransport(timeout=120))

	try:
		year, path = fetch_descriptors(
			client,
			args.out,
			year=args.year,
			overwrite=args.overwrite,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (HTTPError, DownloadError, ValueError) as error:
		sys.exit(f"Error: {error}")

	print(f"MeSH {year} descriptors: {path}")


if __name__ == "__main__":
	main()
