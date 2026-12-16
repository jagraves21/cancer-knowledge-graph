#!/usr/bin/env python3
"""Load Parquet files and build directories into a DuckDB file, one table per file.

Each PATH is a Parquet file or a directory; they can be mixed. A
directory stands for the *.parquet files directly in it (not in its
subdirectories, so rdf/ is ignored). Each file becomes a table named
after the file, and two files with the same name are an error.

If exactly one of the directories has a build.json, its summary becomes
the database_info table. Two or more is an error, since two summaries
cannot be one row. Files given on their own never add one.

The DuckDB file is written to a temporary name and moved into place.

Examples:

	# A source's build directory, with build.json as database_info:
	uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2027 \
		--out data/mesh/mesh2027.duckdb

	# Single files:
	uv run libs/ckg_duckdb/scripts/load.py data/mesh/build2027/descriptors.parquet \
		--out data/test.duckdb
"""

import argparse
import sys
from pathlib import Path

import duckdb

from ckg_duckdb import load_files, parquet_files, read_summary


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("paths", metavar="PATH", nargs="+", type=Path, help="Parquet file or build directory.")
	parser.add_argument("--out", type=Path, required=True, help="DuckDB file to write.")
	parser.add_argument("--overwrite", action="store_true", help="Replace the output file if it already exists.")

	return parser.parse_args()


def gather(paths):
	"""Expand directories to their Parquet files, and find the one build.json summary, if any.

	Returns:
		``(files, info)``: the Parquet files in the order given, and the
		summary for ``database_info`` or ``None``.

	Raises:
		FileNotFoundError: A path does not exist.
		ValueError: A directory has no Parquet files, or two directories
			have a build.json.
	"""
	files = []
	info = None
	info_from = None

	for path in paths:
		if path.is_dir():
			files.extend(parquet_files(path))
			summary = read_summary(path)

			if summary is not None:
				if info_from is not None:
					raise ValueError(f"Two directories have a build.json ({info_from} and {path}); give at most one")

				info, info_from = summary, path
		elif path.is_file():
			files.append(path)
		else:
			raise FileNotFoundError(f"No file or directory at {path}")

	return files, info


def main():
	args = parse_args()

	try:
		files, info = gather(args.paths)
		names = load_files(files, args.out, info=info, overwrite=args.overwrite)
	except (OSError, ValueError, duckdb.Error) as error:
		sys.exit(f"Error: {error}")

	print(f"{len(names)} tables in {args.out}: {', '.join(names)}.")


if __name__ == "__main__":
	main()
