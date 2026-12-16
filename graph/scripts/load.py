#!/usr/bin/env python3
"""Load sources from the config into an existing (or new) TDB2 database.

Each source goes into its own named graph. A graph that already holds
data is skipped, unless --replace is given: then it is dropped and
loaded again, and the database is compacted to give the space back.
Other sources' graphs are left alone. Stop Fuseki first: TDB2 lets one
process at a time open a database.

Examples:

	# Every source in the config that is not loaded yet:
	uv run graph/scripts/load.py --config graph/graph.toml

	# Load PubMed again after a new build:
	uv run graph/scripts/load.py --config graph/graph.toml --replace pubmed
"""

import argparse
import sys
from pathlib import Path

from ckg_graph import ConfigError, Jena, JenaError, ToolNotFoundError, load_config, load_sources


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("sources", nargs="*", help="Names of the sources to load (default: every source).")
	parser.add_argument("--config", type=Path, required=True, help="The graph.toml config file.")
	parser.add_argument("--replace", action="store_true", help="Drop and load again graphs that already hold data.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		config = load_config(args.config)
		sources = config.select(args.sources)

		if not sources:
			raise ConfigError(f"{args.config} lists no [sources]")

		jena = Jena(config.jena_home, config.fuseki_home)
		result = load_sources(jena, config.database, sources, replace=args.replace)
	except (ConfigError, ToolNotFoundError, FileNotFoundError, JenaError, OSError) as error:
		sys.exit(f"Error: {error}")

	print(
		f"Sources loaded: {len(result.loaded)} ({len(result.replaced)} replaced); "
		f"skipped: {len(result.skipped)}; database: {config.database}"
	)


if __name__ == "__main__":
	main()
