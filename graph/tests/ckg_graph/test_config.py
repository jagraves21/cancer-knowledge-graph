from pathlib import Path

import pytest

from ckg_graph.config import ConfigError, Source, load_config, parse_config


VALID = {
	"database": {"path": "data/graph/knowledge"},
	"jena": {"home": "tools/jena", "fuseki_home": "tools/fuseki"},
	"sources": {
		"pubmed": {"graph": "urn:ckg:graph:pubmed", "path": "data/pubmed/build1/rdf"},
		"mesh": {"graph": "https://example.org/graph/mesh", "path": "data/mesh/mesh.nt.gz"},
	},
}


def test_parse_config():
	config = parse_config(VALID)

	assert config.database == Path("data/graph/knowledge")
	assert config.jena_home == Path("tools/jena")
	assert config.fuseki_home == Path("tools/fuseki")
	assert list(config.sources) == ["pubmed", "mesh"]
	assert config.sources["pubmed"] == Source("pubmed", "urn:ckg:graph:pubmed", Path("data/pubmed/build1/rdf"))


def test_jena_table_is_optional():
	config = parse_config({"database": {"path": "db"}})

	assert config.jena_home is None
	assert config.fuseki_home is None
	assert config.sources == {}


def test_load_config_reads_toml(tmp_path):
	path = tmp_path / "graph.toml"
	path.write_text(
		"[database]\npath = 'db'\n\n[sources.pubmed]\ngraph = 'urn:ckg:graph:pubmed'\npath = 'C:\\data\\rdf'\n"
	)

	config = load_config(path)

	assert config.sources["pubmed"].path == Path("C:\\data\\rdf")


@pytest.mark.parametrize(
	("data", "message"),
	[
		({}, "missing \\[database\\]"),
		({"database": {}}, "path must be a non-empty path"),
		({"database": {"path": "db"}, "sources": {"PubMed": {"graph": "urn:a:b", "path": "x"}}}, "lowercase"),
		({"database": {"path": "db"}, "sources": {"pubmed": {"graph": "pubmed", "path": "x"}}}, "absolute IRI"),
		({"database": {"path": "db"}, "sources": {"pubmed": {"graph": "urn:a b", "path": "x"}}}, "absolute IRI"),
		({"database": {"path": "db"}, "sources": {"pubmed": {"graph": "urn:a:b"}}}, "path must be"),
		(
			{
				"database": {"path": "db"},
				"sources": {"a": {"graph": "urn:a:b", "path": "x"}, "b": {"graph": "urn:a:b", "path": "y"}},
			},
			"already used by \\[sources.a\\]",
		),
		({"database": {"path": "db"}, "jena": {"home": 3}}, "home must be"),
	],
)
def test_parse_config_errors(data, message):
	with pytest.raises(ConfigError, match=message):
		parse_config(data)


def test_load_config_errors(tmp_path):
	with pytest.raises(ConfigError, match="Cannot read"):
		load_config(tmp_path / "missing.toml")

	bad = tmp_path / "bad.toml"
	bad.write_text("[database\n")

	with pytest.raises(ConfigError, match="Invalid TOML"):
		load_config(bad)


def test_select():
	config = parse_config(VALID)

	assert [source.name for source in config.select()] == ["pubmed", "mesh"]
	assert [source.name for source in config.select(["mesh", "pubmed", "mesh"])] == ["mesh", "pubmed"]

	with pytest.raises(ConfigError, match="Unknown source: chembl"):
		config.select(["chembl"])


def test_source_files_in_a_directory(rdf_dir):
	source = Source("pubmed", "urn:ckg:graph:pubmed", rdf_dir)

	assert [file.name for file in source.files()] == ["a.nt", "b.nt.gz"]


def test_source_files_single_file(rdf_dir):
	source = Source("pubmed", "urn:ckg:graph:pubmed", rdf_dir / "notes.txt")

	assert source.files() == [rdf_dir / "notes.txt"]


def test_source_files_errors(tmp_path):
	with pytest.raises(FileNotFoundError, match="does not exist"):
		Source("pubmed", "urn:a:b", tmp_path / "missing").files()

	with pytest.raises(FileNotFoundError, match="no RDF files"):
		Source("pubmed", "urn:a:b", tmp_path).files()
