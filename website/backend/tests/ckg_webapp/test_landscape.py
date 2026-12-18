"""Every cancer term's growth between two periods, on its own small tree.

	C04                        Neoplasms (D009369)
	C04.557                    Neoplasms by Histologic Type (D009370)
	C04.588                    Neoplasms by Site (D009371)
	C04.588.180                Breast Neoplasms (D001943)
	C04.588.894.797.520        Lung Neoplasms (D008175), also C08.381.540
	C08.381.540.200            Adenocarcinoma of Lung (D000077192), only under C08

Papers per year (all with one heading; * marks major):

	Breast*:            2010: 2, 2011: 2, 2012: 2, 2013: 2, 2020: 1, 2024: 1
	Lung:               2010: 1, 2011: 1, 2012: 2, 2013: 3
	Adenocarcinoma:     2012: 1    (counts for Lung through its C08 tree number)
	Histologic Type*:   2010: 1    (none later)

With earlier = 2010-2011 and recent = 2012-2013, cancer papers go from
7 to 10 (3.5 to 5 a year, a ratio of 10/7).
"""

import pytest

from .conftest import settings_for


GROWTH = "/api/v1/pubmed/term-growth"
PERIODS = {"earlier": "2010-2011", "recent": "2012-2013", "min_papers": 1}

DESCRIPTORS = [
	("D009369", "Neoplasms", ["C04"]),
	("D009370", "Neoplasms by Histologic Type", ["C04.557"]),
	("D009371", "Neoplasms by Site", ["C04.588"]),
	("D001943", "Breast Neoplasms", ["C04.588.180"]),
	("D008175", "Lung Neoplasms", ["C04.588.894.797.520", "C08.381.540"]),
	("D000077192", "Adenocarcinoma of Lung", ["C08.381.540.200"]),
]

PAPERS = [
	("D001943", True, {2010: 2, 2011: 2, 2012: 2, 2013: 2, 2020: 1, 2024: 1}),
	("D008175", False, {2010: 1, 2011: 1, 2012: 2, 2013: 3}),
	("D000077192", False, {2012: 1}),
	("D009370", True, {2010: 1}),
]


@pytest.fixture
def client(tmp_path, client_for):
	import duckdb

	pubmed = tmp_path / "pubmed.duckdb"
	mesh = tmp_path / "mesh.duckdb"

	with duckdb.connect(str(pubmed)) as connection:
		connection.execute("CREATE TABLE articles (pmid BIGINT PRIMARY KEY, year SMALLINT, journal VARCHAR)")
		connection.execute("CREATE TABLE article_mesh (pmid BIGINT, ui VARCHAR, major BOOLEAN)")
		pmid = 0

		for ui, major, years in PAPERS:
			for year, count in years.items():
				for _ in range(count):
					pmid += 1
					connection.execute("INSERT INTO articles VALUES (?, ?, 'J')", [pmid, year])
					connection.execute("INSERT INTO article_mesh VALUES (?, ?, ?)", [pmid, ui, major])

	with duckdb.connect(str(mesh)) as connection:
		connection.execute("CREATE TABLE descriptors (ui VARCHAR PRIMARY KEY, name VARCHAR, descriptor_class VARCHAR)")
		connection.execute("CREATE TABLE tree_numbers (ui VARCHAR, tree_number VARCHAR, parent VARCHAR)")

		for ui, name, numbers in DESCRIPTORS:
			connection.execute("INSERT INTO descriptors VALUES (?, ?, '1')", [ui, name])

			for number in numbers:
				parent = number.rpartition(".")[0] or None
				connection.execute("INSERT INTO tree_numbers VALUES (?, ?, ?)", [ui, number, parent])

	return client_for(settings_for(pubmed=pubmed, mesh=mesh))


def by_ui(body):
	return {term["ui"]: term for term in body["terms"]}


def test_cancer_papers_in_each_period(client):
	body = client.get(GROWTH, params=PERIODS).json()

	assert body["earlier"] == {"start_year": 2010, "end_year": 2011, "papers": 7, "per_year": 3.5}
	assert body["recent"] == {"start_year": 2012, "end_year": 2013, "papers": 10, "per_year": 5.0}
	assert body["growth"] == pytest.approx(10 / 7 - 1, abs=1e-6)


def test_growth_and_share_growth(client):
	terms = by_ui(client.get(GROWTH, params=PERIODS).json())

	# Lung counts Adenocarcinoma of Lung through its C08 tree number: 2 papers, then 6.
	assert (terms["D008175"]["earlier"]["papers"], terms["D008175"]["recent"]["papers"]) == (2, 6)
	assert terms["D008175"]["growth"] == pytest.approx(2.0, abs=1e-6)
	assert terms["D008175"]["share_growth"] == pytest.approx(3 / (10 / 7) - 1, abs=1e-6)
	# Breast keeps its count, so it loses ground as cancer papers grow.
	assert terms["D001943"]["growth"] == pytest.approx(0.0, abs=1e-6)
	assert terms["D001943"]["share_growth"] == pytest.approx(0.7 - 1, abs=1e-6)
	# Where each term sits in the cancer tree: under C04 only.
	assert terms["D008175"]["tree_numbers"] == ["C04.588.894.797.520"]
	assert terms["D009371"]["tree_numbers"] == ["C04.588"]
	# Neoplasms by Site explodes through C04.588 only, so not Adenocarcinoma of Lung.
	assert (terms["D009371"]["earlier"]["papers"], terms["D009371"]["recent"]["papers"]) == (6, 9)


def test_fastest_gain_first_without_the_root_or_terms_missing_a_period(client):
	body = client.get(GROWTH, params=PERIODS).json()

	# Neoplasms is the baseline; Histologic Type has no recent papers.
	assert [term["name"] for term in body["terms"]] == ["Lung Neoplasms", "Neoplasms by Site", "Breast Neoplasms"]
	assert body["excluded"] == 1


def test_min_papers(client):
	body = client.get(GROWTH, params={**PERIODS, "min_papers": 9}).json()

	# Lung has 8 papers in the two periods; Breast 8; By Site 15.
	assert [term["name"] for term in body["terms"]] == ["Neoplasms by Site"]
	assert body["excluded"] == 3
	assert body["min_papers"] == 9


def test_major_only(client):
	body = client.get(GROWTH, params={**PERIODS, "major_only": "true"}).json()

	# No Lung heading is major; cancer papers count major topics only.
	assert "D008175" not in by_ui(body)
	assert (body["earlier"]["papers"], body["recent"]["papers"]) == (5, 4)
	assert body["major_only"] is True


def test_default_periods_leave_out_the_provisional_years(client):
	body = client.get(GROWTH, params={"min_papers": 1}).json()

	# The newest year is 2024, so 2023 and 2024 are provisional.
	assert body["provisional_from"] == 2023
	assert (body["recent"]["start_year"], body["recent"]["end_year"]) == (2018, 2022)
	assert (body["earlier"]["start_year"], body["earlier"]["end_year"]) == (2013, 2017)


@pytest.mark.parametrize(
	"params",
	[
		{"earlier": "2011-2010", "recent": "2012-2013"},
		{"earlier": "2010", "recent": "2012-2013"},
		{"earlier": "1990-1991", "recent": "2012-2013"},
		{"min_papers": 0},
	],
)
def test_bad_requests(client, params):
	assert client.get(GROWTH, params=params).status_code == 422
