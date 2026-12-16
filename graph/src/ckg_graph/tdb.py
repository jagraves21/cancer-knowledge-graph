"""Create, load and inspect a TDB2 database with Jena's command-line tools.

Every source goes into its own named graph. TDB2 lets one process at a
time open a database, so stop Fuseki before loading.
"""

import json
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .jena import JenaError


PART_SUFFIX = ".part"
OLD_SUFFIX = ".old"

LOCK_HINT = "If Fuseki or another Jena tool has the database open, stop it and try again."


@dataclass
class LoadResult:
	"""What ``load_sources`` or ``make_database`` did, by source name."""

	loaded: list[str] = field(default_factory=list)
	replaced: list[str] = field(default_factory=list)
	skipped: list[str] = field(default_factory=list)


def is_database(path):
	"""Whether ``path`` is a non-empty directory, as a TDB2 database is once created."""
	path = Path(path)

	return path.is_dir() and any(path.iterdir())


def graph_sizes(jena, database):
	"""Return ``{graph IRI: triples}`` for every named graph in the database."""
	output = _query(
		jena,
		database,
		"SELECT ?g (COUNT(*) AS ?triples) WHERE { GRAPH ?g { ?s ?p ?o } } GROUP BY ?g ORDER BY ?g",
	)

	return {
		row["g"]["value"]: int(row["triples"]["value"])
		for row in json.loads(output)["results"]["bindings"]
	}


def has_graph(jena, database, graph):
	"""Whether the named graph holds any triples."""
	output = _query(jena, database, f"ASK WHERE {{ GRAPH <{graph}> {{ ?s ?p ?o }} }}")

	return bool(json.loads(output)["boolean"])


def load_graph(jena, database, graph, files):
	"""Add ``files`` to a named graph with ``tdb2.tdbloader``, creating the database if needed."""
	_wrap(jena.run, "tdb2.tdbloader", "--loc", database, "--graph", graph, *files)


def drop_graph(jena, database, graph):
	"""Remove a named graph. The space is only given back by ``compact``."""
	with _text_file(f"DROP SILENT GRAPH <{graph}>\n", ".ru") as update:
		_wrap(jena.run, "tdb2.tdbupdate", "--loc", database, f"--update={update}", capture=True)


def compact(jena, database):
	"""Compact the database, dropping the space left by removed graphs."""
	_wrap(jena.run, "tdb2.tdbcompact", "--loc", database, "--deleteOld")


def load_sources(jena, database, sources, *, replace=False, log=print):
	"""Load each source into its named graph.

	A graph that already holds triples is skipped, or, with ``replace``,
	dropped and loaded again; the database is then compacted. A missing
	database is created (and not queried, since the config gives every
	source its own graph).

	Raises:
		FileNotFoundError: If a source has no RDF files.
		JenaError: If a Jena tool fails.
	"""
	database = Path(database)
	result = LoadResult()
	exists = is_database(database)

	# Find every source's files first, so a typo fails before any loading.
	files = {source.name: source.files() for source in sources}

	for source in sources:
		present = exists and has_graph(jena, database, source.graph)

		if present and not replace:
			log(f"{source.name}: <{source.graph}> already has data; skipped (use --replace to load it again)")
			result.skipped.append(source.name)
			continue

		if present:
			log(f"{source.name}: dropping <{source.graph}>")
			drop_graph(jena, database, source.graph)
			result.replaced.append(source.name)

		count = len(files[source.name])
		log(f"{source.name}: loading {count} file{'s' if count != 1 else ''} into <{source.graph}>")
		load_graph(jena, database, source.graph, files[source.name])
		result.loaded.append(source.name)

	if result.replaced:
		log("Compacting the database")
		compact(jena, database)

	return result


def make_database(jena, database, sources, *, replace=False, log=print):
	"""Create a new database holding every source, each in its named graph.

	The database is built as ``<database>.part`` and moved into place
	when every source has loaded, so a failed build never leaves a
	half-loaded database behind.

	Raises:
		FileExistsError: If ``database`` exists and ``replace`` is false.
		FileNotFoundError: If a source has no RDF files.
		JenaError: If a Jena tool fails.
	"""
	database = Path(database)

	if database.exists() and not replace:
		raise FileExistsError(f"{database} already exists; use --replace to build it again")

	part = database.with_name(database.name + PART_SUFFIX)
	old = database.with_name(database.name + OLD_SUFFIX)

	for leftover in (part, old):
		if leftover.exists():
			shutil.rmtree(leftover)

	part.parent.mkdir(parents=True, exist_ok=True)

	try:
		result = load_sources(jena, part, sources, log=log)
	except BaseException:
		shutil.rmtree(part, ignore_errors=True)
		raise

	if database.exists():
		database.rename(old)
		part.rename(database)
		shutil.rmtree(old)
	else:
		part.rename(database)

	return result


def _query(jena, database, query):
	with _text_file(query + "\n", ".rq") as file:
		return _wrap(
			jena.run, "tdb2.tdbquery", "--loc", database, f"--query={file}", "--results=json", capture=True
		)


def _wrap(run, *args, **kwargs):
	try:
		return run(*args, **kwargs)
	except JenaError as error:
		raise JenaError(f"{error}. {LOCK_HINT}") from error


class _text_file:
	"""A temporary text file, removed on exit (closed first, so Windows can open it too)."""

	def __init__(self, text, suffix):
		self.text = text
		self.suffix = suffix

	def __enter__(self):
		with tempfile.NamedTemporaryFile("w", suffix=self.suffix, delete=False, encoding="utf-8") as file:
			file.write(self.text)

		self.path = Path(file.name)

		return self.path

	def __exit__(self, *exc):
		self.path.unlink(missing_ok=True)
