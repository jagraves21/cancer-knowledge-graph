#!/usr/bin/env python3
"""Write a DuckDB database of MeSH descriptors and tree numbers.

--in is a descriptor file from fetch.py (desc{year}.gz, or .xml). The
database gets the descriptors (UI, name, class), their tree numbers, and
the MeSH year from the file name. It is written to a temporary file and
moved into place, so --out is never left half written.

Example:

	uv run sources/mesh/scripts/make_db.py --in data/mesh/raw/xmlmesh/desc2027.gz \
		--out data/mesh/mesh2027.duckdb
"""

import argparse
import sys
from pathlib import Path

from ckg_mesh.database import make_database
from ckg_mesh.parse import MeshParseError


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", type=Path, required=True, help="MeSH descriptor file (desc{year}.gz or .xml).")
	parser.add_argument("--out", type=Path, required=True, help="DuckDB file to write; replaced if it exists.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		result = make_database(args.source, args.out)
	except (OSError, MeshParseError) as error:
		sys.exit(f"Error: {error}")

	year = f"MeSH {result.mesh_year}" if result.mesh_year else "MeSH (year unknown)"
	print(f"{result.descriptors:,} descriptors and {result.tree_numbers:,} tree numbers ({year}) in {args.out}.")


if __name__ == "__main__":
	main()
