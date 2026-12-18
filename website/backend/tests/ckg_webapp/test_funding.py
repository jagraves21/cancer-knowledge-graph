"""Grant support and funders for a term, on its own small tree.

	C04.588.180                Breast Neoplasms (D001943)
	C04.588.894.797.520        Lung Neoplasms (D008175)
	C04.588.894.797.520.109    Small Cell Lung Carcinoma (D055752)

Papers (PMID: year, MeSH with * for major, grants as agency / country):

	1: 2020, Lung, NCI NIH HHS / United States twice (two grants)
	2: 2020, Lung*, Cancer Research UK / United Kingdom, NHLBI NIH HHS / United States
	3: 2021, Small Cell*, NCI NIH HHS / United States
	4: 2021, Lung, no grants
	5: 2022, Breast*, NCI NIH HHS / United States
	6: no year, Lung, NCI NIH HHS / United States
	7: 2023, Lung, Wellcome Trust / no country
"""

import pytest

from .conftest import settings_for


FUNDING = "/api/v1/pubmed/funding"

DESCRIPTORS = [
	("D001943", "Breast Neoplasms", ["C04.588.180"]),
	("D008175", "Lung Neoplasms", ["C04.588.894.797.520"]),
	("D055752", "Small Cell Lung Carcinoma", ["C04.588.894.797.520.109"]),
]

NCI = ("CA1", "CA", "NCI NIH HHS", "United States")

ARTICLES = [
	(1, 2020, [("D008175", False)], [NCI, ("CA2", "CA", "NCI NIH HHS", "United States")]),
	(2, 2020, [("D008175", True)], [("C1", None, "Cancer Research UK", "United Kingdom"), ("HL1", "HL", "NHLBI NIH HHS", "United States")]),
	(3, 2021, [("D055752", True)], [NCI]),
	(4, 2021, [("D008175", False)], []),
	(5, 2022, [("D001943", True)], [NCI]),
	(6, None, [("D008175", False)], [NCI]),
	(7, 2023, [("D008175", False)], [(None, None, "Wellcome Trust", None)]),
]


@pytest.fixture
def client(tmp_path, client_for):
	import duckdb

	pubmed = tmp_path / "pubmed.duckdb"
	mesh = tmp_path / "mesh.duckdb"

	with duckdb.connect(str(pubmed)) as connection:
		connection.execute(
			"CREATE TABLE articles (pmid BIGINT PRIMARY KEY, year SMALLINT, journal VARCHAR, "
			"grants STRUCT(id VARCHAR, acronym VARCHAR, agency VARCHAR, country VARCHAR)[])"
		)
		connection.execute("CREATE TABLE article_mesh (pmid BIGINT, ui VARCHAR, major BOOLEAN)")

		for pmid, year, headings, grants in ARTICLES:
			rows = [{"id": i, "acronym": a, "agency": g, "country": c} for i, a, g, c in grants]
			connection.execute("INSERT INTO articles VALUES (?, ?, 'J', ?)", [pmid, year, rows])

			for ui, major in headings:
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


def by_name(body):
	return {funder["name"]: [(item["year"], item["papers"]) for item in funder["counts"]] for funder in body["funders"]}


def test_papers_with_a_grant(client):
	body = client.get(FUNDING, params={"term": "D008175"}).json()

	assert body["term"] == {"ui": "D008175", "name": "Lung Neoplasms"}
	# PMID 5 is Breast, PMID 6 has no year; 2022 has no Lung papers but is listed.
	assert [(item["year"], item["papers"], item["with_grant"]) for item in body["counts"]] == [
		(2020, 2, 2),
		(2021, 2, 1),
		(2022, 0, 0),
		(2023, 1, 1),
	]
	assert (body["total"], body["with_grant"]) == (5, 4)


def test_agencies_most_first_a_paper_once_per_agency(client):
	body = client.get(FUNDING, params={"term": "D008175"}).json()

	assert body["by"] == "agency"
	# PMID 1 lists two NCI grants and counts once.
	assert [funder["name"] for funder in body["funders"]] == [
		"NCI NIH HHS",
		"Cancer Research UK",
		"NHLBI NIH HHS",
		"Wellcome Trust",
	]
	assert by_name(body)["NCI NIH HHS"] == [(2020, 1), (2021, 1), (2022, 0), (2023, 0)]
	assert body["other_funders"] == 0


def test_countries(client):
	body = client.get(FUNDING, params={"term": "D008175", "by": "country"}).json()

	# PMID 2 has two US agencies and counts once for the United States; Wellcome has no country.
	assert by_name(body) == {
		"United States": [(2020, 2), (2021, 1), (2022, 0), (2023, 0)],
		"United Kingdom": [(2020, 1), (2021, 0), (2022, 0), (2023, 0)],
	}


def test_limit_and_other_funders(client):
	body = client.get(FUNDING, params={"term": "D008175", "limit": 1}).json()

	assert [funder["name"] for funder in body["funders"]] == ["NCI NIH HHS"]
	assert body["other_funders"] == 3


def test_without_narrower_terms(client):
	body = client.get(FUNDING, params={"term": "D008175", "include_narrower": "false"}).json()

	# PMID 3 is indexed with Small Cell only.
	assert by_name(body)["NCI NIH HHS"] == [(2020, 1), (2021, 0), (2022, 0), (2023, 0)]


def test_major_only(client):
	body = client.get(FUNDING, params={"term": "D008175", "major_only": "true"}).json()

	assert [(item["year"], item["papers"], item["with_grant"]) for item in body["counts"]] == [(2020, 1, 1), (2021, 1, 1)]


@pytest.mark.parametrize(
	("params", "status"),
	[
		({"term": "D999999"}, 404),
		({"term": "lung"}, 422),
		({"term": "D008175", "by": "acronym"}, 422),
		({"term": "D008175", "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D008175", "limit": 21}, 422),
		({}, 422),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(FUNDING, params=params).status_code == status
