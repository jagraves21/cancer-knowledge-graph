#!/usr/bin/env python3
"""Create a TDB2 database holding every source in the config, each in its named graph.

The database is built as <path>.part and moved into place once every
source has loaded, so a failed build leaves nothing half loaded. Stop
Fuseki first if it serves the database you are replacing.

Examples:

	uv run graph/scripts/make_db.py --config graph/graph.toml

	# Build it again from scratch, after new builds of the sources:
	uv run graph/scripts/make_db.py --config graph/graph.toml --replace
"""

import argparse
import sys
from pathlib import Path

from ckg_graph import ConfigError, Jena, JenaError, ToolNotFoundError, load_config, make_database


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--config", type=Path, required=True, help="The graph.toml config file.")
	parser.add_argument("--replace", action="store_true", help="Replace the database if it exists.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		config = load_config(args.config)
		sources = config.select()

		if not sources:
			raise ConfigError(f"{args.config} lists no [sources]")

		jena = Jena(config.jena_home, config.fuseki_home)
		result = make_database(jena, config.database, sources, replace=args.replace)
	except (ConfigError, ToolNotFoundError, FileNotFoundError, FileExistsError, JenaError, OSError) as error:
		sys.exit(f"Error: {error}")

	print(f"Sources loaded: {', '.join(result.loaded)}; database: {config.database}")


if __name__ == "__main__":
	main()
