"""Graph database for the Cancer Knowledge Graph.

Loads the RDF that the sources' builds write into an Apache Jena TDB2
database, one named graph per source, and serves it read-only with
Fuseki. Jena and Fuseki are run as external programs.

Modules:

- ``ckg_graph.config``: the ``graph.toml`` file (database, Jena folders, sources).
- ``ckg_graph.jena``: find and run Jena's tools on macOS, Linux and Windows.
- ``ckg_graph.tdb``: create a database, load, replace and list named graphs.
- ``ckg_graph.fuseki``: the Fuseki configuration and command line.
"""

from .config import ConfigError, GraphConfig, Source, load_config, parse_config
from .fuseki import DEFAULT_DATASET, DEFAULT_PORT, endpoint_url, fuseki_config, server_command
from .jena import Jena, JenaError, ToolNotFoundError
from .tdb import (
	LoadResult,
	compact,
	drop_graph,
	graph_sizes,
	has_graph,
	is_database,
	load_graph,
	load_sources,
	make_database,
)


__all__ = [
	"ConfigError",
	"GraphConfig",
	"Source",
	"load_config",
	"parse_config",
	"DEFAULT_DATASET",
	"DEFAULT_PORT",
	"endpoint_url",
	"fuseki_config",
	"server_command",
	"Jena",
	"JenaError",
	"ToolNotFoundError",
	"LoadResult",
	"compact",
	"drop_graph",
	"graph_sizes",
	"has_graph",
	"is_database",
	"load_graph",
	"load_sources",
	"make_database",
]
