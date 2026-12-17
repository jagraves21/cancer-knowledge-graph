from pathlib import Path

import pytest

from ckg_webapp.config import ConfigError, load_settings, parse_settings


def test_reads_stores(tmp_path):
	path = tmp_path / "webapp.toml"
	path.write_text(
		'[stores.pubmed]\nkind = "duckdb"\npath = "data/pubmed.duckdb"\n\n'
		'[stores.mesh]\nkind = "duckdb"\npath = "data/mesh.duckdb"\n'
	)

	settings = load_settings(path)

	assert list(settings.stores) == ["pubmed", "mesh"]
	assert settings.stores["pubmed"].kind == "duckdb"
	assert settings.stores["pubmed"].path == Path("data/pubmed.duckdb")


def test_example_config_is_valid():
	example = Path(__file__).parents[2] / "webapp.example.toml"

	assert set(load_settings(example).stores) == {"pubmed", "mesh"}


def test_no_stores_is_allowed():
	assert parse_settings({}).stores == {}


@pytest.mark.parametrize(
	("table", "message"),
	[
		({"kind": "sparql", "path": "x"}, "kind must be one of duckdb"),
		({"path": "x"}, "kind must be one of duckdb"),
		({"kind": "duckdb"}, "needs a path"),
		({"kind": "duckdb", "path": ""}, "needs a path"),
	],
)
def test_bad_store(table, message):
	with pytest.raises(ConfigError, match=message):
		parse_settings({"stores": {"pubmed": table}})


def test_bad_store_name():
	with pytest.raises(ConfigError, match="store names"):
		parse_settings({"stores": {"Pub-Med": {"kind": "duckdb", "path": "x"}}})


def test_missing_file(tmp_path):
	with pytest.raises(ConfigError, match="Cannot read"):
		load_settings(tmp_path / "nowhere.toml")


def test_invalid_toml(tmp_path):
	path = tmp_path / "webapp.toml"
	path.write_text("[stores.pubmed\n")

	with pytest.raises(ConfigError, match="Invalid TOML"):
		load_settings(path)
