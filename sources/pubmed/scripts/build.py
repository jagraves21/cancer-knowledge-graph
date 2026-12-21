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

Articles that do not match the PubMed DTD, such as ones with an empty
PublicationTypeList, are left out and printed as warnings. Every run
writes logs/build_YYYY-MM-DD_HH-MM-SS.log in the output directory, named
by the local time it started, with a header about the run and a table of
the articles left out (from every input, not only the ones read this
run). The log is written even when nothing was left out or the build
failed.

Examples:

	uv run sources/pubmed/scripts/build.py --in data/pubmed/raw2026-10 --out data/pubmed/build2026-10 \
		--mesh-filter data/mesh/build2026/neoplasms.txt --workers 4

	uv run sources/pubmed/scripts/build.py --in https://ftp.ncbi.nlm.nih.gov/pubmed/ \
		--out data/pubmed/build2026-quick --limit 1 --rate 0.1

	uv run sources/pubmed/scripts/build.py --in http://127.0.0.1:8000/pubmed/ --out data/pubmed/build
"""

import argparse
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from ckg_utils.http import HTTPError, HTTPTransport
from ckg_utils.progress import TqdmProgress

from ckg_pubmed.builder import (
	BuildInputError,
	build,
	load_mesh_filter,
	local_inputs,
	log_path,
	remote_inputs,
	write_build_log,
)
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


def options(args):
	"""The options of this run, as they would be typed."""
	parts = [f"--workers {args.workers}"]

	for flag, value in (
		("--limit", args.limit),
		("--rate", args.rate),
		("--salt", args.salt or None),
		("--mesh-filter", args.mesh_filter),
	):
		if value is not None:
			parts.append(f"{flag} {value}")

	return " ".join(parts)


def main():
	args = parse_args()
	logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
	started = datetime.now().astimezone()
	result = None
	error = None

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
	except (BuildInputError, HTTPError, PubMedParseError, ValueError, OSError) as caught:
		error = caught

	header = [("Input", args.source), ("Output", str(args.out)), ("Options", options(args))]

	if result is None:
		header.append(("Result", f"failed: {error}"))
	else:
		header += [
			("Result", "finished"),
			("Files read", f"{result.parsed:,} ({result.parse_skipped:,} unchanged)"),
			("Articles", f"{result.articles:,} ({result.rdf_articles:,} in the RDF)"),
		]

	log = write_build_log(
		log_path(args.out, started),
		started=started,
		finished=datetime.now().astimezone(),
		header=header,
		invalid=result.invalid if result else None,
	)

	if result is None:
		sys.exit(f"Error: {error}\nLog: {log}")

	print(
		f"{result.articles:,} articles in {args.out / 'articles.parquet'}; "
		f"{result.rdf_articles:,} in the RDF.\n"
		f"Read {result.parsed} files ({result.parse_skipped} unchanged); "
		f"wrote {result.rdf_written} RDF files ({result.rdf_skipped} unchanged, {result.rdf_removed} removed).\n"
		f"Left out {len(result.invalid):,} articles that do not match the PubMed DTD.\n"
		f"Log: {log}"
	)


if __name__ == "__main__":
	main()
