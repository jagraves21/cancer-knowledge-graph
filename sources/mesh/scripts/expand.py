#!/usr/bin/env python3
"""Write every MeSH descriptor under some tree numbers to a file for build.py --mesh-filter.

A root is a tree number (C04), a category letter (C) or a descriptor UI
(D009369, meaning all of its tree numbers). A descriptor is written if
any of its tree numbers is a root or below one. The output has one UI
per line with the descriptor's name as a comment.

Examples:

	# Everything under C04 Neoplasms:
	uv run sources/mesh/scripts/expand.py --in data/mesh/raw/xmlmesh/desc2027.gz \
		--root C04 --out data/mesh/neoplasms.txt

	uv run sources/pubmed/scripts/build.py --in data/pubmed/sample10 --out data/pubmed/build10 \
		--mesh-filter data/mesh/neoplasms.txt
"""

import argparse
import sys
from pathlib import Path

from ckg_mesh.filters import write_mesh_filter
from ckg_mesh.parse import MeshParseError, read_descriptors
from ckg_mesh.tree import UnknownRootError, descriptors_under, resolve_roots


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", type=Path, required=True, help="MeSH descriptor file (desc{year}.gz or .xml).")
	parser.add_argument(
		"--root",
		action="append",
		required=True,
		help="Tree number, category letter or descriptor UI to expand; repeat for several.",
	)
	parser.add_argument("--out", type=Path, required=True, help="Filter file to write.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		descriptors = read_descriptors(args.source)
		roots = resolve_roots(descriptors, args.root)
	except (OSError, MeshParseError, UnknownRootError) as error:
		sys.exit(f"Error: {error}")

	found = descriptors_under(descriptors, roots)

	header = [
		"MeSH descriptors under " + ", ".join(f"{root.query} ({root.label})" for root in roots),
		f"From {args.source.name}: {len(found)} of {len(descriptors)} descriptors.",
		"Made by sources/mesh/scripts/expand.py for build.py --mesh-filter.",
		"",
	]

	write_mesh_filter(args.out, found, header)

	print(f"Wrote {len(found)} descriptor UIs to {args.out}")


if __name__ == "__main__":
	main()
