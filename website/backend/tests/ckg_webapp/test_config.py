from itertools import product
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


EXAMPLES = Path(__file__).parents[2] / "examples"

# Each build's name in the examples, and its directory in docs/local-setup/.
PUBMED = {"quick": "build2026-quick", "10": "build2026-10"}
REPORTER = {"quick": "build-quick", "full": "build"}
TRIALS = {"quick": "build-quick", "full": "build"}


def example_builds():
	"""The PubMed, RePORTER, and trials build that each example should have."""
	builds = {
		f"2026-pubmed-{pubmed}-reporter-{reporter}-trials-{trials}.toml": (pubmed, reporter, trials)
		for pubmed, reporter, trials in product(PUBMED, REPORTER, TRIALS)
	}

	return {"quick.toml": ("quick", "quick", "quick"), "full.toml": ("10", "full", "full"), **builds}


def test_there_is_an_example_for_every_combination_of_builds():
	assert {path.name for path in EXAMPLES.iterdir()} == set(example_builds())


@pytest.mark.parametrize(("name", "builds"), example_builds().items())
def test_example_configs_are_valid(name, builds):
	pubmed, reporter, trials = builds
	stores = load_settings(EXAMPLES / name).stores

	assert {store: settings.path for store, settings in stores.items()} == {
		"pubmed": Path(f"data/pubmed/{PUBMED[pubmed]}/pubmed.duckdb"),
		"mesh": Path("data/mesh/build2026/mesh.duckdb"),
		"reporter": Path(f"data/reporter/{REPORTER[reporter]}/reporter.duckdb"),
		"clinicaltrials": Path(f"data/clinicaltrials/{TRIALS[trials]}/clinicaltrials.duckdb"),
		# The drug sources and PubTator3 have one build each.
		"drugsfda": Path("data/drugsfda/build/drugsfda.duckdb"),
		"chembl": Path("data/chembl/build/chembl.duckdb"),
		"pubtator3": Path("data/pubtator3/build/pubtator3.duckdb"),
	}
	# Its own comment says how to copy it.
	assert f"cp website/backend/examples/{name} " in (EXAMPLES / name).read_text(encoding="utf-8")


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
