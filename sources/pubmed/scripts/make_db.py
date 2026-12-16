#!/usr/bin/env python3
"""Write a DuckDB database from a build's articles.parquet.

--build is a directory written by build.py. --source is the local PubMed
directory the build read (from fetch.py); when given, its sample
settings are recorded in the database so readers can tell sample counts
from full ones. The database is written to a temporary file and moved
into place, so --out is never left half written.

Example:

	uv run sources/pubmed/scripts/make_db.py --build data/pubmed/build10 \
		--source data/pubmed/sample10 --out data/pubmed/pubmed10.duckdb
"""

import argparse
import sys
from pathlib import Path

from ckg_pubmed.database import make_database
from ckg_pubmed.download import MANIFEST_NAME, Manifest


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--build", type=Path, required=True, help="Build directory (from build.py).")
	parser.add_argument("--out", type=Path, required=True, help="DuckDB file to write; replaced if it exists.")
	parser.add_argument(
		"--source",
		type=Path,
		help="Local PubMed directory the build read, to record its sample settings.",
	)

	return parser.parse_args()


def main():
	args = parse_args()
	sample = None

	if args.source is not None:
		if not (args.source / MANIFEST_NAME).is_file():
			sys.exit(f"Error: no {MANIFEST_NAME} in {args.source}")

		sample = Manifest.load(args.source).sample

	try:
		result = make_database(args.build, args.out, sample=sample)
	except (FileNotFoundError, OSError) as error:
		sys.exit(f"Error: {error}")

	print(
		f"{result.articles:,} articles, {result.mesh_rows:,} MeSH rows and "
		f"{result.grant_rows:,} grant rows in {args.out}."
	)


if __name__ == "__main__":
	main()
