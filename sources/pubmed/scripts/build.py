#!/usr/bin/env python3
"""Build the all-papers Parquet table and the RDF graph from PubMed's files.

--in is a local directory filled by fetch.py (and fetch_recent.py), or
the URL of NCBI's /pubmed/ or a mirror, read as a stream. Every input is
read once into Parquet parts; the newest record of each PMID wins and
deleted PMIDs are dropped. The output directory gets articles.parquet
(every article), rdf/*.nt.gz (only articles with a MeSH descriptor
from --mesh-filter, or all of them without it), and build.json, which
records the article count, year range, and the sample settings.

--limit reads only the lowest-numbered files of baseline/ and
updatefiles/, and --rate and --salt keep only the PMIDs fetch.py would
keep, as each file is read. Together they make a small build straight
from NCBI with no local copy. The sample recorded in build.json is
--rate and --salt when given, otherwise the local directory's.

Run it again after fetching new update files: only what changed is redone.

Examples:

	uv run sources/pubmed/scripts/build.py --in data/pubmed/raw2026-10 --out data/pubmed/build2026-10 \
		--mesh-filter data/mesh/build2026/neoplasms.txt --workers 4

	uv run sources/pubmed/scripts/build.py --in https://ftp.ncbi.nlm.nih.gov/pubmed/ \
		--out data/pubmed/build2026-quick --limit 1 --rate 0.1

	uv run sources/pubmed/scripts/build.py --in http://127.0.0.1:8000/pubmed/ --out data/pubmed/build
"""

import argparse
import os
import sys
from pathlib import Path

from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.progress import TqdmProgress

from ckg_pubmed.builder import BuildInputError, build, load_mesh_filter, local_inputs, remote_inputs
from ckg_pubmed.download import BulkClient, Manifest
from ckg_pubmed.parse import PubMedParseError


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", required=True, help="Local PubMed directory, or a PubMed root URL.")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")
	parser.add_argument("--limit", type=int, help="Read at most this many data files per directory (the lowest-numbered ones).")
	parser.add_argument("--rate", type=float, help="Keep this fraction of PMIDs, from 0 to 1, as fetch.py --rate does.")
	parser.add_argument("--salt", default="", help="Salt for the PMID hash with --rate (default \"\").")
	parser.add_argument("--mesh-filter", type=Path, help="File of MeSH UIs, one per line; only matching articles go into the RDF.")
	parser.add_argument(
		"--workers",
		type=int,
		default=min(4, os.cpu_count() or 1),
		help="Processes for reading and writing files (default: up to 4).",
	)
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		if args.source.startswith(("http://", "https://")):
			inputs = remote_inputs(BulkClient(args.source, HTTPTransport(timeout=120)), limit=args.limit)
			sample = None
		else:
			inputs = local_inputs(args.source, limit=args.limit)
			sample = Manifest.load(args.source).sample

		mesh_filter = load_mesh_filter(args.mesh_filter) if args.mesh_filter else None

		result = build(
			inputs,
			args.out,
			sample=sample,
			rate=args.rate,
			salt=args.salt,
			mesh_filter=mesh_filter,
			workers=args.workers,
			progress=TqdmProgress(disable=args.no_progress),
		)
	except (BuildInputError, HTTPError, PubMedParseError, ValueError, OSError) as error:
		sys.exit(f"Error: {error}")

	print(
		f"{result.articles:,} articles in {args.out / 'articles.parquet'}; "
		f"{result.rdf_articles:,} in the RDF.\n"
		f"Read {result.parsed} files ({result.parse_skipped} unchanged); "
		f"wrote {result.rdf_written} RDF files ({result.rdf_skipped} unchanged, {result.rdf_removed} removed)."
	)


if __name__ == "__main__":
	main()
