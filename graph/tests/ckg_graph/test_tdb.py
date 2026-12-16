import pytest

from ckg_graph.config import Source
from ckg_graph.jena import JenaError
from ckg_graph.tdb import graph_sizes, has_graph, is_database, load_sources, make_database


@pytest.fixture
def sources(rdf_dir, tmp_path):
	mesh = tmp_path / "mesh.nt"
	mesh.write_text("")

	return [
		Source("pubmed", "urn:ckg:graph:pubmed", rdf_dir),
		Source("mesh", "urn:ckg:graph:mesh", mesh),
	]


def tools(jena):
	return [command[0] for command in jena.runner.commands]


def test_load_sources_into_a_new_database(jena, sources, tmp_path):
	database = tmp_path / "db"
	result = load_sources(jena, database, sources, log=lambda _: None)

	assert result.loaded == ["pubmed", "mesh"]
	assert is_database(database)
	# A new database is not queried before loading, and nothing is compacted.
	assert tools(jena) == ["tdb2.tdbloader", "tdb2.tdbloader"]

	loader = jena.runner.commands[0]
	assert loader[1:5] == ["--loc", str(database), "--graph", "urn:ckg:graph:pubmed"]
	assert [arg.rsplit("/", 1)[-1].rsplit("\\", 1)[-1] for arg in loader[5:]] == ["a.nt", "b.nt.gz"]


def test_load_sources_skips_loaded_graphs(jena, sources, tmp_path):
	database = tmp_path / "db"
	load_sources(jena, database, sources[:1], log=lambda _: None)
	jena.runner.commands.clear()

	result = load_sources(jena, database, sources, log=lambda _: None)

	assert result.skipped == ["pubmed"]
	assert result.loaded == ["mesh"]
	assert tools(jena) == ["tdb2.tdbquery", "tdb2.tdbquery", "tdb2.tdbloader"]


def test_load_sources_replace_drops_loads_and_compacts(jena, sources, tmp_path):
	database = tmp_path / "db"
	load_sources(jena, database, sources, log=lambda _: None)
	jena.runner.commands.clear()

	result = load_sources(jena, database, sources[:1], replace=True, log=lambda _: None)

	assert result.replaced == ["pubmed"]
	assert result.loaded == ["pubmed"]
	assert tools(jena) == ["tdb2.tdbquery", "tdb2.tdbupdate", "tdb2.tdbloader", "tdb2.tdbcompact"]
	assert jena.runner.commands[-1][1:] == ["--loc", str(database), "--deleteOld"]


def test_load_sources_checks_every_source_before_loading(jena, sources, tmp_path):
	missing = Source("chembl", "urn:ckg:graph:chembl", tmp_path / "missing")

	with pytest.raises(FileNotFoundError):
		load_sources(jena, tmp_path / "db", [*sources, missing], log=lambda _: None)

	assert jena.runner.commands == []


def test_graph_sizes_and_has_graph(jena, sources, tmp_path):
	database = tmp_path / "db"
	load_sources(jena, database, sources, log=lambda _: None)

	assert graph_sizes(jena, database) == {"urn:ckg:graph:mesh": 1, "urn:ckg:graph:pubmed": 2}
	assert has_graph(jena, database, "urn:ckg:graph:mesh")
	assert not has_graph(jena, database, "urn:ckg:graph:chembl")


def test_make_database(jena, sources, tmp_path):
	database = tmp_path / "graph" / "knowledge"
	result = make_database(jena, database, sources, log=lambda _: None)

	assert result.loaded == ["pubmed", "mesh"]
	assert is_database(database)
	assert sorted(path.name for path in database.parent.iterdir()) == ["knowledge"]
	# Loaded into the .part directory, then moved into place.
	assert jena.runner.commands[0][2] == str(tmp_path / "graph" / "knowledge.part")


def test_make_database_refuses_to_overwrite(jena, sources, tmp_path):
	database = tmp_path / "knowledge"
	database.mkdir()

	with pytest.raises(FileExistsError, match="--replace"):
		make_database(jena, database, sources, log=lambda _: None)


def test_make_database_replace(jena, sources, tmp_path):
	database = tmp_path / "knowledge"
	database.mkdir()
	(database / "old-data").write_text("")

	make_database(jena, database, sources, replace=True, log=lambda _: None)

	assert (database / "Data-0001").is_dir()
	assert not (database / "old-data").exists()
	assert sorted(path.name for path in tmp_path.iterdir() if path.name.startswith("knowledge")) == ["knowledge"]


def test_make_database_failure_leaves_the_old_database(jena, sources, tmp_path):
	database = tmp_path / "knowledge"
	database.mkdir()
	(database / "old-data").write_text("")
	jena.runner.fail = "tdb2.tdbloader"

	with pytest.raises(JenaError, match="stop it and try again"):
		make_database(jena, database, sources, replace=True, log=lambda _: None)

	assert (database / "old-data").exists()
	assert not (tmp_path / "knowledge.part").exists()
