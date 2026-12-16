#!/usr/bin/env python3
"""Load Parquet files into a DuckDB file, one table per file.

Give exactly one of:

- --in DIR: a source's build directory. Every *.parquet directly in it
  becomes a table named after the file, and the summary in its
  build.json becomes the database_info table.
- FILE ...: Parquet files, each a table named after the file.
- --table NAME=FILE (repeatable): Parquet files with the table names
  you choose.

The DuckDB file is written to a temporary name and moved into place.

Examples:

	uv run libs/ckg_duckdb/scripts/load.py --in data/mesh/build2027 \
		--out data/mesh/mesh2027.duckdb

	uv run libs/ckg_duckdb/scripts/load.py --out data/test.duckdb \
		data/mesh/build2027/descriptors.parquet

	uv run libs/ckg_duckdb/scripts/load.py --out data/test.duckdb \
		--table names=data/mesh/build2027/descriptors.parquet
"""

import argparse
import sys
from pathlib import Path

import duckdb

from ckg_duckdb import load, load_files, load_tables


def parse_args():
	parser = argparse.ArgumentParser(
		description=__doc__.splitlines()[0],
		epilog="Give exactly one of --in, FILE, or --table.",
	)

	parser.add_argument("files", metavar="FILE", nargs="*", type=Path, help="Parquet file; the table is named after the file.")
	parser.add_argument("--in", dest="build_dir", type=Path, help="Build directory: its *.parquet files and build.json.")
	parser.add_argument("--table", action="append", default=[], metavar="NAME=FILE", help="Parquet file as the table NAME; repeat for several.")
	parser.add_argument("--out", type=Path, required=True, help="DuckDB file to write.")
	parser.add_argument("--overwrite", action="store_true", help="Replace the output file if it already exists.")

	args = parser.parse_args()
	given = sum(bool(value) for value in (args.build_dir, args.files, args.table))

	if given != 1:
		parser.error("give exactly one of --in, FILE, or --table")

	return args


def parse_tables(values):
	"""``["name=path", ...]`` to ``{name: Path}``."""
	tables = {}

	for value in values:
		name, sep, path = value.partition("=")

		if not sep or not name or not path:
			sys.exit(f"Error: --table takes NAME=FILE, not {value!r}")

		if name in tables:
			sys.exit(f"Error: table {name} given twice")

		tables[name] = Path(path)

	return tables


def main():
	args = parse_args()

	try:
		if args.build_dir:
			names = load(args.build_dir, args.out, overwrite=args.overwrite)
		elif args.files:
			names = load_files(args.files, args.out, overwrite=args.overwrite)
		else:
			names = load_tables(parse_tables(args.table), args.out, overwrite=args.overwrite)
	except (OSError, ValueError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	print(f"{len(names)} tables in {args.out}: {', '.join(names)}.")


if __name__ == "__main__":
	main()
