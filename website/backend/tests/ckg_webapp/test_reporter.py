"""NIH's dollars per fiscal year, on a small RePORTER store.

Awards (application ID: fiscal year, total cost, institutes):

	1: FY2020, 1000, NCI 1000
	2: FY2020, 600, NHLBI 400 and NCI 200
	3: FY2020, a part of award 1 (NULL total, NCI 300), already in award 1
	4: FY2022, 500, NIA 500
	5: FY2022, no total and no institutes
"""

import duckdb
import pytest

from .conftest import make_mesh, make_pubmed, settings_for


DOLLARS = "/api/v1/reporter/dollars-per-year"
TERM_DOLLARS = "/api/v1/reporter/term-dollars"

PROJECTS = [
	(1, 2020, None, 1000, [("NCI", 1000)]),
	(2, 2020, None, 600, [("NHLBI", 400), ("NCI", 200)]),
	(3, 2020, "0001", None, [("NCI", 300)]),
	(4, 2022, None, 500, [("NIA", 500)]),
	(5, 2022, None, None, []),
]


def make_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE projects (application_id BIGINT, fiscal_year SMALLINT, subproject_id VARCHAR, "
			"total_cost BIGINT, funding_ics STRUCT(ic VARCHAR, amount BIGINT)[])"
		)

		for application_id, year, subproject, total, fundings in PROJECTS:
			connection.execute(
				"INSERT INTO projects VALUES (?, ?, ?, ?, ?)",
				[application_id, year, subproject, total, [{"ic": ic, "amount": amount} for ic, amount in fundings]],
			)

	return path


@pytest.fixture
def client(tmp_path, client_for):
	return client_for(settings_for(reporter=make_reporter(tmp_path / "reporter.duckdb")))


def test_dollars_per_year(client):
	body = client.get(DOLLARS).json()

	assert (body["start_year"], body["end_year"], body["total"]) == (2020, 2022, 2100)
	assert body["dollars"] == [
		{"fiscal_year": 2020, "dollars": 1600, "awards": 2},
		{"fiscal_year": 2021, "dollars": 0, "awards": 0},
		{"fiscal_year": 2022, "dollars": 500, "awards": 2},
	]
	assert [(item["name"], item["total"]) for item in body["institutes"]] == [("NCI", 1200), ("NIA", 500), ("NHLBI", 400)]
	assert body["institutes"][0]["dollars"] == [
		{"fiscal_year": 2020, "dollars": 1200},
		{"fiscal_year": 2021, "dollars": 0},
		{"fiscal_year": 2022, "dollars": 0},
	]
	assert body["other_institutes"] == 0


def test_limit_and_range(client):
	body = client.get(DOLLARS, params={"start_year": 2021, "end_year": 2023, "limit": 1}).json()

	assert [item["fiscal_year"] for item in body["dollars"]] == [2021, 2022, 2023]
	assert body["total"] == 500
	assert [item["name"] for item in body["institutes"]] == ["NIA"]
	assert body["other_institutes"] == 0

	body = client.get(DOLLARS, params={"limit": 1}).json()

	assert [item["name"] for item in body["institutes"]] == ["NCI"] and body["other_institutes"] == 2


def test_an_empty_range(client):
	body = client.get(DOLLARS, params={"start_year": 1990, "end_year": 1990}).json()

	assert body["dollars"] == [{"fiscal_year": 1990, "dollars": 0, "awards": 0}]
	assert body["institutes"] == [] and body["total"] == 0


def test_bad_requests(client):
	assert client.get(DOLLARS, params={"start_year": 2022, "end_year": 2020}).status_code == 422
	assert client.get(DOLLARS, params={"limit": 0}).status_code == 422


def test_needs_the_reporter_store(stores, client_for):
	response = client_for(settings_for(**stores)).get(DOLLARS)

	assert response.status_code == 503
	assert "reporter" in response.json()["detail"]


# For term-dollars, with the papers and MeSH tree of conftest. Projects
# (core project number: fiscal year and total cost; papers listed):
#
#	R01CA000001: FY2020 1000, FY2021 2000; papers 1 (Lung) and 4 (Breast*)
#	P01HL000002: FY2020 900, plus a part with no total; papers 2 (Small Cell*
#	             and Lung), 6 (Lung, the organ), and 999, not in PubMed
#	U01CA000003: FY2022 300; paper 3 (Adenocarcinoma of Lung*, only under C08)

LINKED_PROJECTS = [
	("R01CA000001", 2020, None, 1000),
	("R01CA000001", 2021, None, 2000),
	("P01HL000002", 2020, None, 900),
	("P01HL000002", 2020, "0001", None),
	("U01CA000003", 2022, None, 300),
]

LINKS = [
	(1, "R01CA000001"),
	(4, "R01CA000001"),
	(2, "P01HL000002"),
	(6, "P01HL000002"),
	(999, "P01HL000002"),
	(3, "U01CA000003"),
]


def make_linked_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE projects (core_project_num VARCHAR, fiscal_year SMALLINT, subproject_id VARCHAR, total_cost BIGINT)"
		)
		connection.executemany("INSERT INTO projects VALUES (?, ?, ?, ?)", LINKED_PROJECTS)
		connection.execute("CREATE TABLE project_publications (pmid BIGINT, core_project_num VARCHAR)")
		connection.executemany("INSERT INTO project_publications VALUES (?, ?)", LINKS)

	return path


@pytest.fixture
def linked(tmp_path, client_for):
	folder = tmp_path / "linked"
	folder.mkdir()

	return client_for(
		settings_for(
			pubmed=make_pubmed(folder / "pubmed.duckdb"),
			mesh=make_mesh(folder / "mesh.duckdb"),
			reporter=make_linked_reporter(folder / "reporter.duckdb"),
		)
	)


def dollars_of(body):
	return {item["fiscal_year"]: item["dollars"] for item in body["dollars"]}


def test_term_dollars_are_shared_through_papers(linked):
	body = linked.get(TERM_DOLLARS, params={"term": "D008175"}).json()

	# R01: half of each year (paper 1 of 2). P01: half (paper 2 of the two in
	# PubMed), all of it Lung's with narrower terms. U01: paper 3 sits under
	# Lung Neoplasms in C08.
	assert body["term"] == {"ui": "D008175", "name": "Lung Neoplasms"}
	assert dollars_of(body) == {2020: 500 + 450, 2021: 1000, 2022: 300}
	assert body["total"] == 2250
	assert (body["papers"], body["projects"]) == (3, 3)
	assert body["dollars"][0] == {"fiscal_year": 2020, "dollars": 950, "projects": 2}


def test_term_dollars_without_narrower_terms(linked):
	body = linked.get(TERM_DOLLARS, params={"term": "D008175", "include_narrower": "false"}).json()

	# Paper 2's share is split between Small Cell and Lung.
	assert dollars_of(body) == {2020: 500 + 225, 2021: 1000}
	assert (body["papers"], body["projects"]) == (2, 2)


def test_term_dollars_by_major_topics(linked):
	body = linked.get(TERM_DOLLARS, params={"term": "D008175", "major_only": "true"}).json()

	assert dollars_of(body) == {2020: 450, 2021: 0, 2022: 300}


def test_terms_that_do_not_overlap_add_up(linked):
	neoplasms = dollars_of(linked.get(TERM_DOLLARS, params={"term": "D009369"}).json())
	breast = dollars_of(linked.get(TERM_DOLLARS, params={"term": "D001943"}).json())

	assert breast == {2020: 500, 2021: 1000}
	# Paper 3 is only under C08, so Neoplasms does not reach it.
	assert neoplasms == {2020: 500 + 450 + 500, 2021: 2000}


def test_term_dollars_range(linked):
	body = linked.get(TERM_DOLLARS, params={"term": "D008175", "start_year": 2021, "end_year": 2023}).json()

	assert dollars_of(body) == {2021: 1000, 2022: 300, 2023: 0}
	assert body["projects"] == 2


def test_a_term_outside_the_cancer_tree_gets_nothing(linked):
	body = linked.get(TERM_DOLLARS, params={"term": "D008168"}).json()

	assert body["dollars"] == [] and body["total"] == 0 and body["start_year"] is None


def test_term_dollars_bad_requests(linked, stores, client_for):
	assert linked.get(TERM_DOLLARS, params={"term": "D999999"}).status_code == 404
	assert linked.get(TERM_DOLLARS, params={"term": "lung"}).status_code == 422
	assert linked.get(TERM_DOLLARS, params={"term": "D008175", "start_year": 2022, "end_year": 2020}).status_code == 422
	assert client_for(settings_for(**stores)).get(TERM_DOLLARS, params={"term": "D008175"}).status_code == 503
