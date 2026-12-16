"""Read the graph database's config file.

The config file is TOML. It names the TDB2 database, where to find
Jena and Fuseki, and one ``[sources.<name>]`` table per source to load
into the database, each into its own named graph:

	[database]
	path = "data/graph/knowledge"

	[jena]
	home = "tools/apache-jena-6.3.0"
	fuseki_home = "tools/apache-jena-fuseki-6.3.0"

	[sources.pubmed]
	graph = "urn:ckg:graph:pubmed"
	path = "data/pubmed/build1/rdf"

``[jena]`` is optional: without it, the tools are looked up on PATH.
A source's ``path`` is one RDF file or a directory of them. Relative
paths are relative to the directory the scripts are run from, like
every path given to the repo's scripts.
"""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


# Triples files a source directory may hold; Jena tells the syntax from the extension.
# Quads formats (.nq, .trig) name their own graphs, so they are not loaded.
RDF_SUFFIXES = (".nt", ".ttl")
GZIP_SUFFIX = ".gz"

_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_IRI = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|\\^`]+$")


class ConfigError(ValueError):
	"""Raised when the config file is missing or malformed."""


def is_rdf_file(path):
	"""Whether ``path`` has an RDF extension Jena reads, gzipped or not."""
	name = path.name.lower().removesuffix(GZIP_SUFFIX)

	return name.endswith(RDF_SUFFIXES)


@dataclass(frozen=True)
class Source:
	"""One ``[sources.<name>]`` table: RDF to load into one named graph."""

	name: str
	graph: str
	path: Path

	def files(self):
		"""Return the RDF files to load, sorted by name.

		Raises:
			FileNotFoundError: If ``path`` does not exist, or is a
				directory with no RDF files in it.
		"""
		if self.path.is_file():
			return [self.path]

		if not self.path.is_dir():
			raise FileNotFoundError(f"Source {self.name}: {self.path} does not exist")

		files = sorted(
			(file for file in self.path.iterdir() if file.is_file() and is_rdf_file(file)),
			key=lambda file: file.name,
		)

		if not files:
			raise FileNotFoundError(f"Source {self.name}: no RDF files in {self.path}")

		return files


@dataclass(frozen=True)
class GraphConfig:
	"""Everything the scripts need: the database, the Jena folders and the sources."""

	database: Path
	jena_home: Path | None = None
	fuseki_home: Path | None = None
	sources: dict[str, Source] = field(default_factory=dict)

	def select(self, names=()):
		"""Return the named sources, in the order given, or every source if none are named.

		Raises:
			ConfigError: If a name is not in the config.
		"""
		if not names:
			return list(self.sources.values())

		unknown = [name for name in names if name not in self.sources]

		if unknown:
			raise ConfigError(f"Unknown source: {', '.join(unknown)} (the config has {', '.join(self.sources) or 'none'})")

		return [self.sources[name] for name in dict.fromkeys(names)]


def load_config(path):
	"""Read ``path`` into a ``GraphConfig``.

	Raises:
		ConfigError: If the file cannot be read or parsed, or does not
			describe a database and valid sources.
	"""
	path = Path(path)

	try:
		data = tomllib.loads(path.read_text(encoding="utf-8"))
	except OSError as error:
		raise ConfigError(f"Cannot read config file {path}: {error}") from error
	except tomllib.TOMLDecodeError as error:
		raise ConfigError(f"Invalid TOML in {path}: {error}") from error

	return parse_config(data, source=str(path))


def parse_config(data, *, source="config"):
	"""Turn an already-parsed config ``dict`` into a ``GraphConfig``."""
	database = _table(data, "database", source, required=True)
	database_path = _path(database, "path", f"{source}: [database]", required=True)

	jena = _table(data, "jena", source)
	jena_home = _path(jena, "home", f"{source}: [jena]")
	fuseki_home = _path(jena, "fuseki_home", f"{source}: [jena]")

	tables = _table(data, "sources", source)
	sources = {}
	graphs = {}

	for name, table in tables.items():
		where = f"{source}: [sources.{name}]"

		if not _NAME.match(name):
			raise ConfigError(f"{where}: source names are lowercase letters, digits and _, starting with a letter")

		if not isinstance(table, dict):
			raise ConfigError(f"{where} must be a table")

		graph = table.get("graph")

		if not isinstance(graph, str) or not _IRI.match(graph):
			raise ConfigError(f"{where}: graph must be an absolute IRI, such as urn:ckg:graph:{name}")

		if graph in graphs:
			raise ConfigError(f"{where}: graph {graph} is already used by [sources.{graphs[graph]}]")

		graphs[graph] = name
		sources[name] = Source(name=name, graph=graph, path=_path(table, "path", where, required=True))

	return GraphConfig(
		database=database_path,
		jena_home=jena_home,
		fuseki_home=fuseki_home,
		sources=sources,
	)


def _table(data, key, source, *, required=False):
	table = data.get(key)

	if table is None:
		if required:
			raise ConfigError(f"{source}: missing [{key}] table")

		return {}

	if not isinstance(table, dict):
		raise ConfigError(f"{source}: [{key}] must be a table")

	return table


def _path(table, key, where, *, required=False):
	value = table.get(key)

	if value is None and not required:
		return None

	if not isinstance(value, str) or not value:
		raise ConfigError(f"{where}: {key} must be a non-empty path")

	return Path(value)
