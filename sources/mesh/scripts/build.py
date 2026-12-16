#!/usr/bin/env python3
"""Write Parquet files of MeSH descriptors and tree numbers.

--in is a descriptor file from fetch.py (desc{year}.gz, or .xml). The
output directory gets descriptors.parquet (UI, name, class),
tree_numbers.parquet (UI, tree number, parent), and build.json, which
records the source file, the MeSH year from its name, and the counts.
Each file is written to a temporary name and moved into place.

Example:

	uv run sources/mesh/scripts/build.py --in data/mesh/raw/xmlmesh/desc2027.gz \
		--out data/mesh/build2027
"""

import argparse
import sys
from pathlib import Path

from ckg_mesh.builder import build
from ckg_mesh.parse import MeshParseError


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", type=Path, required=True, help="MeSH descriptor file (desc{year}.gz or .xml).")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		result = build(args.source, args.out)
	except (OSError, MeshParseError) as error:
		sys.exit(f"Error: {error}")

	year = f"MeSH {result.mesh_year}" if result.mesh_year else "MeSH (year unknown)"
	print(f"{result.descriptors:,} descriptors and {result.tree_numbers:,} tree numbers ({year}) in {args.out}.")


if __name__ == "__main__":
	main()
