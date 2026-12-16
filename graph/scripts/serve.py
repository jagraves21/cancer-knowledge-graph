#!/usr/bin/env python3
"""Serve the TDB2 database read-only with Fuseki, until Ctrl-C.

Queries go to http://localhost:<port>/<dataset>/sparql. Without GRAPH,
a query sees every source's graph together (TDB2's union default
graph); GRAPH <iri> picks one source. Nothing can be written through
the server, and it only listens on this machine unless --public is
given.

Examples:

	uv run graph/scripts/serve.py --config graph/graph.toml

	uv run graph/scripts/serve.py --config graph/graph.toml --port 3031 --dataset ckg

	# Write the Fuseki configuration instead, to run Fuseki some other way:
	uv run graph/scripts/serve.py --config graph/graph.toml --write-config data/graph/fuseki.ttl
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ckg_graph import ConfigError, Jena, ToolNotFoundError, is_database, load_config
from ckg_graph.fuseki import (
	DEFAULT_DATASET,
	DEFAULT_PORT,
	endpoint_url,
	server_command,
	server_environment,
	write_fuseki_config,
)


def parse_args():
	parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])

	parser.add_argument("--config", type=Path, required=True, help="The graph.toml config file.")
	parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Port to listen on (default {DEFAULT_PORT}).")
	parser.add_argument("--dataset", default=DEFAULT_DATASET, help=f"Dataset name in the URL (default {DEFAULT_DATASET}).")
	parser.add_argument("--public", action="store_true", help="Listen on every network interface, not only this machine.")
	parser.add_argument("--no-union", action="store_true", help="Queries without GRAPH see an empty default graph.")
	parser.add_argument("--write-config", type=Path, help="Write the Fuseki configuration to this file and exit.")

	return parser.parse_args()


def main():
	args = parse_args()
	options = {"dataset": args.dataset, "union_default_graph": not args.no_union}

	try:
		config = load_config(args.config)

		# Fuseki would quietly create an empty database at a wrong path.
		if not is_database(config.database):
			raise FileNotFoundError(f"No database at {config.database}; create it with make_db.py")

		if args.write_config:
			write_fuseki_config(args.write_config, config.database, **options)
			print(f"Wrote {args.write_config}")
			return

		jena = Jena(config.jena_home, config.fuseki_home)
		jena.tool("fuseki-server")
	except (ConfigError, ToolNotFoundError, FileNotFoundError, ValueError, OSError) as error:
		sys.exit(f"Error: {error}")

	# Fuseki's work area and the dataset configuration go in a temporary folder, removed on exit.
	# Fuseki runs from that folder too: Fuseki 4 would take a webapp/ folder in the current
	# directory (such as this repository's) for its own web pages and serve no datasets.
	base = Path(tempfile.mkdtemp(prefix="ckg-fuseki-"))

	try:
		fuseki_file = write_fuseki_config(base / "dataset.ttl", config.database, **options)
		command = server_command(jena, fuseki_file, port=args.port, localhost=not args.public)
		print(f"Serving {config.database} at {endpoint_url(args.dataset, args.port)} (Ctrl-C to stop)", flush=True)
		code = subprocess.run(command, cwd=base, env=server_environment(base), check=False).returncode
	except KeyboardInterrupt:
		code = 0
	except (ValueError, OSError) as error:
		sys.exit(f"Error: {error}")
	finally:
		shutil.rmtree(base, ignore_errors=True)

	if code != 0:
		sys.exit(f"Error: fuseki-server exited with code {code}")


if __name__ == "__main__":
	main()
