"""A term's papers that NIH projects list, on the stores of conftest and a small RePORTER store.

Projects (core project number: fiscal years, total cost, title; papers listed):

	R01CA000001: FY2020 1000 "Lung one" (NCI 1000), FY2021 2000 "Lung two"
	             (NCI 500, NIEHS 1600), UNIV A; papers 1 (Lung) and 4 (Breast*)
	P01HL000002: FY2020 900 (NHLBI 450 and NIA 450, a tie), UNIV B, plus a part with no total
	             (NCI 5000, not counted); papers 2 (Small Cell* and Lung) and
	             999, not in PubMed
	U01CA000003: FY2022, no total or institutes yet, UNIV C; paper 2
	R21CA000009: listed for paper 3 (Adenocarcinoma of Lung*) but not in projects
"""

import duckdb
import pytest

from .conftest import make_mesh, make_pubmed, settings_for


PAPERS = "/api/v1/reporter/term-papers"

PROJECTS = [
	("R01CA000001", 2020, None, 1000, "R01", [("NCI", 1000)], "UNIV A", "Lung one"),
	("R01CA000001", 2021, None, 2000, "R01", [("NCI", 500), ("NIEHS", 1600)], "UNIV A", "Lung two"),
	("P01HL000002", 2020, None, 900, "P01", [("NIA", 450), ("NHLBI", 450)], "UNIV B", "Program"),
	("P01HL000002", 2020, "0001", None, "P01", [("NCI", 5000)], "UNIV B", "A part"),
	("U01CA000003", 2022, None, None, "U01", [], "UNIV C", "Trial"),
]

LINKS = [
	(1, "R01CA000001"),
	(4, "R01CA000001"),
	(2, "P01HL000002"),
	(999, "P01HL000002"),
	(2, "U01CA000003"),
	(3, "R21CA000009"),
]


def make_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE projects (core_project_num VARCHAR, fiscal_year SMALLINT, subproject_id VARCHAR, total_cost BIGINT, "
			"activity VARCHAR, funding_ics STRUCT(ic VARCHAR, amount BIGINT)[], org_name VARCHAR, title VARCHAR)"
		)
		connection.executemany(
			"INSERT INTO projects VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
			[(*row[:5], [{"ic": ic, "amount": amount} for ic, amount in row[5]], *row[6:]) for row in PROJECTS],
		)
		connection.execute("CREATE TABLE project_publications (pmid BIGINT, core_project_num VARCHAR)")
		connection.executemany("INSERT INTO project_publications VALUES (?, ?)", LINKS)

	return path


@pytest.fixture
def client(tmp_path, client_for):
	folder = tmp_path / "linked"
	folder.mkdir()

	return client_for(
		settings_for(
			pubmed=make_pubmed(folder / "pubmed.duckdb"),
			mesh=make_mesh(folder / "mesh.duckdb"),
			reporter=make_reporter(folder / "reporter.duckdb"),
		)
	)


def pmids_of(body):
	return [paper["pmid"] for paper in body["papers"]]


def test_term_papers(client):
	body = client.get(PAPERS, params={"term": "D008175"}).json()

	assert body["term"] == {"ui": "D008175", "name": "Lung Neoplasms"}
	assert body["total"] == 3 and body["offset"] == 0
	assert pmids_of(body) == [3, 2, 1]  # Adenocarcinoma of Lung sits under Lung Neoplasms in C08.

	small_cell = body["papers"][1]

	assert (small_cell["year"], small_cell["journal"]) == (2020, "J")
	assert small_cell["grants"] == [
		{
			"core_project_num": "P01HL000002", "title": "Program", "activity": "P01", "institute": "NHLBI",
			"organization": "UNIV B", "first_year": 2020, "last_year": 2020, "dollars": 900,
		},
		{
			"core_project_num": "U01CA000003", "title": "Trial", "activity": "U01", "institute": None,
			"organization": "UNIV C", "first_year": None, "last_year": None, "dollars": 0,
		},
	]

	grant = body["papers"][2]["grants"][0]

	assert (grant["title"], grant["institute"], grant["first_year"], grant["last_year"], grant["dollars"]) == (
		"Lung two", "NIEHS", 2020, 2021, 3000,
	)


def test_narrower_terms_and_major_topics(client):
	assert pmids_of(client.get(PAPERS, params={"term": "D008175", "include_narrower": False}).json()) == [2, 1]
	assert pmids_of(client.get(PAPERS, params={"term": "D009369"}).json()) == [4, 2, 1]
	assert pmids_of(client.get(PAPERS, params={"term": "D009369", "major_only": True}).json()) == [4, 2]


def test_a_project_not_in_the_store_is_still_named(client):
	body = client.get(PAPERS, params={"term": "D000077192"}).json()

	assert body["papers"][0]["grants"] == [
		{
			"core_project_num": "R21CA000009", "title": None, "activity": None, "institute": None,
			"organization": None, "first_year": None, "last_year": None, "dollars": 0,
		},
	]


def test_years_and_pages(client):
	body = client.get(PAPERS, params={"term": "D009369", "start_year": 2020, "end_year": 2021}).json()

	assert (body["start_year"], body["end_year"], body["total"], pmids_of(body)) == (2020, 2021, 1, [2])

	body = client.get(PAPERS, params={"term": "D009369", "limit": 2, "offset": 2}).json()

	assert body["total"] == 3 and body["offset"] == 2 and pmids_of(body) == [1]


def test_bad_requests(client, stores, client_for):
	assert client.get(PAPERS, params={"term": "D999999"}).status_code == 404
	assert client.get(PAPERS, params={"term": "lung"}).status_code == 422
	assert client.get(PAPERS, params={"term": "D008175", "start_year": 2022, "end_year": 2020}).status_code == 422
	assert client.get(PAPERS, params={"term": "D008175", "limit": 0}).status_code == 422
	assert client.get(PAPERS, params={"term": "D008175", "offset": -1}).status_code == 422
	assert client_for(settings_for(**stores)).get(PAPERS, params={"term": "D008175"}).status_code == 503
