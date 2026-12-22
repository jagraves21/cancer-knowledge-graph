"""One NIH project, on the PubMed store of conftest and a small RePORTER store.

R01CA000001 has awards in FY2020 (1000) and FY2022 (2000), none in FY2021,
a part with no total in FY2022, and a newer title, organization, and
investigators in FY2022. It lists papers 1 (2019), 4 (2022), 5 (no
year), and 999, which the PubMed store does not have. R21CA000009 has
papers but no awards.
"""

import datetime

import duckdb
import pytest

from .conftest import make_pubmed, settings_for


PROJECT = "/api/v1/reporter/projects/"

COLUMNS = (
	"application_id BIGINT, fiscal_year SMALLINT, core_project_num VARCHAR, full_project_num VARCHAR, subproject_id VARCHAR, "
	"total_cost BIGINT, title VARCHAR, activity VARCHAR, ic_name VARCHAR, org_name VARCHAR, org_city VARCHAR, "
	"org_state VARCHAR, org_country VARCHAR, pi_names VARCHAR[], project_start DATE, project_end DATE"
)

START, END = datetime.date(2019, 7, 1), datetime.date(2024, 6, 30)

PROJECTS = [
	(1, 2020, "R01CA000001", "1R01CA000001-01", None, 1000, "Old title", "R01", "NATIONAL CANCER INSTITUTE",
		"UNIV A", "AUSTIN", "TX", "UNITED STATES", ["ONE, A"], START, END),
	(2, 2022, "R01CA000001", "5R01CA000001-03", None, 2000, "Lung title", "R01", "NATIONAL CANCER INSTITUTE",
		"UNIV B", "BOSTON", "MA", "UNITED STATES", ["ONE, A", "TWO, B"], START, END),
	(3, 2022, "R01CA000001", "5R01CA000001-03", "0001", None, "A part", "R01", "NATIONAL CANCER INSTITUTE",
		"UNIV C", "CHICAGO", "IL", "UNITED STATES", ["THREE, C"], START, END),
]

LINKS = [(1, "R01CA000001"), (4, "R01CA000001"), (5, "R01CA000001"), (999, "R01CA000001"), (3, "R21CA000009")]


def make_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(f"CREATE TABLE projects ({COLUMNS})")
		connection.executemany(f"INSERT INTO projects VALUES ({', '.join('?' * 16)})", PROJECTS)
		connection.execute("CREATE TABLE project_publications (pmid BIGINT, core_project_num VARCHAR)")
		connection.executemany("INSERT INTO project_publications VALUES (?, ?)", LINKS)

	return path


@pytest.fixture
def client(tmp_path, client_for):
	folder = tmp_path / "linked"
	folder.mkdir()

	return client_for(
		settings_for(pubmed=make_pubmed(folder / "pubmed.duckdb"), reporter=make_reporter(folder / "reporter.duckdb"))
	)


def test_a_project(client):
	body = client.get(PROJECT + "R01CA000001").json()

	assert {key: body[key] for key in ("core_project_num", "application_id", "title", "activity", "institute", "organization")} == {
		"core_project_num": "R01CA000001", "application_id": 2, "title": "Lung title", "activity": "R01",
		"institute": "NATIONAL CANCER INSTITUTE", "organization": "UNIV B",
	}
	assert (body["city"], body["state"], body["country"]) == ("BOSTON", "MA", "UNITED STATES")
	assert body["investigators"] == ["ONE, A", "TWO, B"]
	assert (body["project_start"], body["project_end"]) == ("2019-07-01", "2024-06-30")
	assert body["total"] == 3000
	assert body["years"] == [
		{"fiscal_year": 2020, "dollars": 1000, "award": "1R01CA000001-01"},
		{"fiscal_year": 2021, "dollars": 0, "award": None},
		{"fiscal_year": 2022, "dollars": 2000, "award": "5R01CA000001-03"},
	]
	assert (body["papers_total"], body["papers_in_pubmed"], body["offset"]) == (4, 3, 0)
	assert body["papers"] == [
		{"pmid": 4, "year": 2022, "journal": "J", "in_pubmed": True},
		{"pmid": 1, "year": 2019, "journal": "J", "in_pubmed": True},
		{"pmid": 5, "year": None, "journal": "J", "in_pubmed": True},
		{"pmid": 999, "year": None, "journal": None, "in_pubmed": False},
	]


def test_pages_of_papers(client):
	body = client.get(PROJECT + "R01CA000001", params={"limit": 2, "offset": 1}).json()

	assert body["offset"] == 1 and [paper["pmid"] for paper in body["papers"]] == [1, 5]


def test_a_project_with_papers_but_no_awards(client):
	body = client.get(PROJECT + "r21ca000009").json()

	assert body["core_project_num"] == "R21CA000009" and body["title"] is None
	assert body["years"] == [] and body["total"] == 0 and body["investigators"] == []
	assert [paper["pmid"] for paper in body["papers"]] == [3]


def test_bad_requests(client, tmp_path, client_for):
	assert client.get(PROJECT + "R01CA999999").status_code == 404
	assert client.get(PROJECT + "R01-CA").status_code == 422
	assert client.get(PROJECT + "R01CA000001", params={"limit": 0}).status_code == 422
	assert client_for(settings_for(pubmed=make_pubmed(tmp_path / "pubmed.duckdb"))).get(PROJECT + "R01CA000001").status_code == 503
