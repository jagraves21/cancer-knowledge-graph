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


@pytest.mark.parametrize(("reporter", "reporter_build"), [("quick", "build-quick"), ("full", "build")])
@pytest.mark.parametrize(("pubmed", "pubmed_build"), [("quick", "build2026-quick"), ("10", "build2026-10")])
def test_example_configs_are_valid(pubmed, pubmed_build, reporter, reporter_build):
	example = Path(__file__).parents[2] / "examples" / f"2026-pubmed-{pubmed}-reporter-{reporter}.toml"
	stores = load_settings(example).stores

	assert set(stores) == {"pubmed", "mesh", "reporter", "clinicaltrials", "drugsfda", "chembl", "pubtator3"}
	assert stores["pubmed"].path == Path(f"data/pubmed/{pubmed_build}/pubmed.duckdb")
	assert stores["mesh"].path == Path("data/mesh/build2026/mesh.duckdb")
	assert stores["reporter"].path == Path(f"data/reporter/{reporter_build}/reporter.duckdb")
	# The drug sources and PubTator3 have one build each.
	assert stores["drugsfda"].path == Path("data/drugsfda/build/drugsfda.duckdb")
	assert stores["chembl"].path == Path("data/chembl/build/chembl.duckdb")
	assert stores["pubtator3"].path == Path("data/pubtator3/build/pubtator3.duckdb")
	# The trials build is the same kind as the RePORTER one.
	assert stores["clinicaltrials"].path == Path(f"data/clinicaltrials/{reporter_build}/clinicaltrials.duckdb")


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
