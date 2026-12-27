#!/usr/bin/env python3
"""Write Parquet tables of approved drugs, their names, the diseases they treat, and the genes they act on.

--in is a directory filled by fetch.py.

The output directory gets drugs.parquet, drug_names.parquet,
drug_indications.parquet, indication_refs.parquet, drug_targets.parquet,
and build.json, which summarises the build.

Example:

	uv run sources/chembl/scripts/build.py --in data/chembl/raw --out data/chembl/build
"""

import argparse
import sys
from pathlib import Path

import duckdb
from ckg_utils.progress import TqdmProgress

from ckg_chembl.builder import build


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--in", dest="source", type=Path, required=True, help="Directory from fetch.py.")
	parser.add_argument("--out", type=Path, required=True, help="Output directory.")
	parser.add_argument("--no-progress", action="store_true", help="Do not draw progress bars.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		result = build(args.source, args.out, progress=TqdmProgress(disable=args.no_progress))
	except (OSError, ValueError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	print(
		f"{result.drugs:,} drugs, {result.drug_names:,} names, {result.drug_indications:,} indications, "
		f"{result.indication_refs:,} references, and {result.drug_targets:,} targets in {args.out}."
	)


if __name__ == "__main__":
	main()
