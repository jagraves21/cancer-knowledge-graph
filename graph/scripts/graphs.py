#!/usr/bin/env python3
"""List the named graphs in a TDB2 database, with their triple counts and sources.

Example:

	uv run graph/scripts/graphs.py --config graph/graph.toml
"""

import argparse
import sys
from pathlib import Path

from ckg_graph import ConfigError, Jena, JenaError, ToolNotFoundError, graph_sizes, is_database, load_config


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--config", type=Path, required=True, help="The graph.toml config file.")

	return parser.parse_args()


def main():
	args = parse_args()

	try:
		config = load_config(args.config)

		if not is_database(config.database):
			raise FileNotFoundError(f"No database at {config.database}; create it with make_db.py")

		jena = Jena(config.jena_home, config.fuseki_home)
		sizes = graph_sizes(jena, config.database)
	except (ConfigError, ToolNotFoundError, FileNotFoundError, JenaError, OSError) as error:
		sys.exit(f"Error: {error}")

	names = {source.graph: source.name for source in config.sources.values()}
	graphs = list(sizes) + [graph for graph in names if graph not in sizes]
	width = max((len(graph) for graph in graphs), default=0)

	for graph in graphs:
		triples = f"{sizes[graph]:>14,}" if graph in sizes else f"{'not loaded':>14}"
		print(f"{graph:<{width}}  {triples}  {names.get(graph, '(not in the config)')}")

	count = len(sizes)
	print(f"{count} graph{'s' if count != 1 else ''}, {sum(sizes.values()):,} triples in {config.database}.")


if __name__ == "__main__":
	main()
