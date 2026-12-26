#!/usr/bin/env python3
"""Write Parquet tables of the relations in PubMed abstracts and of human genes.

--in is a directory filled by fetch.py. With --mesh-filter, only
relations with a disease on that list are kept, such as every cancer.

The output directory gets relations.parquet, genes.parquet, and
build.json, which summarises the build.

Example:

	uv run sources/pubtator3/scripts/build.py --in data/pubtator3/raw --out data/pubtator3/build \\
		--mesh-filter data/mesh/build2026/neoplasms.txt
"""

import argparse
import sys
from pathlib import Path

import duckdb
from ckg_utils.filters import load_mesh_filter
from ckg_utils.progress import TqdmProgress

from ckg_pubtator3.builder import build


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", type=Path, required=True, help="Directory from fetch.py.")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")
	parser.add_argument("--mesh-filter", type=Path, help="File of MeSH UIs, one per line; only relations with one of these diseases are kept.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		mesh_filter = load_mesh_filter(args.mesh_filter) if args.mesh_filter else None
		result = build(
			args.source, args.out, mesh_filter=mesh_filter, progress=TqdmProgress(disable=args.no_progress)
		)
	except (OSError, ValueError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	print(
		f"{result.relations:,} relations and {result.genes:,} human genes in {args.out}. "
		f"Misread genes, counted once per paper: {result.genes_corrected:,} corrected and {result.genes_left_out:,} left out."
	)


if __name__ == "__main__":
	main()
