"""Where a term's NIH dollars go, on a small RePORTER store with the papers and MeSH tree of conftest.

Projects (core project number: fiscal year, total cost, organization,
place, and PIs; papers listed):

	R01CA000001: FY2004 1000 at UNIV OF X (no ID yet), FY2020 2000 at
	             UNIVERSITY OF X (ID 111), Boston MA; PIs 10 and 20 in 2020,
	             10 alone in 2004; papers 1 (Lung) and 4 (Breast*)
	P01HL000002: FY2020 900 at UNIV OF X (no ID, but the name has 111
	             elsewhere), Boston MA; PI 30; plus a part with no total;
	             papers 2 (Small Cell* and Lung), 6 (Lung, the organ),
	             and 999, not in PubMed
	U01CA000003: FY2022 300 at UNIV OF TORONTO (ID 222), Canada; PI 40;
	             paper 3 (Adenocarcinoma of Lung*, only under C08)
	ZIACA000005: FY2022 200, NIH's own lab (no country, no state); PI 30;
	             paper 1
	R21CA000006: FY2021 100 at NEW PLACE (no ID anywhere), Houston TX; no PI;
	             paper 1

PI 10 first leads an award in FY2004; PI 30's first is FY1999, on
another term's project (Z99).
"""

import duckdb
import pytest

from .conftest import make_mesh, make_pubmed, settings_for


RECIPIENTS = "/api/v1/reporter/term-recipients"
INVESTIGATORS = "/api/v1/reporter/term-investigators"

COLUMNS = (
	"core_project_num VARCHAR, fiscal_year SMALLINT, subproject_id VARCHAR, total_cost BIGINT, activity VARCHAR, "
	"org_name VARCHAR, org_ipf_code VARCHAR, org_city VARCHAR, org_state VARCHAR, org_country VARCHAR, "
	"pi_ids VARCHAR[], pi_names VARCHAR[]"
)

US = "UNITED STATES"

PROJECTS = [
	("R01CA000001", 2004, None, 1000, "R01", "UNIV OF X", None, "BOSTON", "MA", US, ["10"], ["DOE, J"]),
	("R01CA000001", 2020, None, 2000, "R01", "UNIVERSITY OF X", "111", "BOSTON", "MA", US, ["10", "20"], ["DOE, JANE", "ROE, R"]),
	("Z99", 2018, None, 50, "R01", "UNIV OF X", "111", "BOSTON", "MA", US, ["30"], ["POE, P"]),
	("Z98", 1999, None, 50, "R01", "UNIV OF X", None, "BOSTON", "MA", US, ["30"], ["POE, P"]),
	("P01HL000002", 2020, None, 900, "P01", "UNIV OF X", None, "BOSTON", "MA", US, ["30"], ["POE, P"]),
	("P01HL000002", 2020, "0001", None, "P01", "UNIV OF X", None, "BOSTON", "MA", US, ["30"], ["POE, P"]),
	("U01CA000003", 2022, None, 300, "U01", "UNIV OF TORONTO", "222", "TORONTO", None, "CANADA", ["40"], ["LOE, L"]),
	("ZIACA000005", 2022, None, 200, "ZIA", "DIVISION OF BASIC SCIENCES - NCI", None, None, None, None, ["30"], ["POE, PAT"]),
	("R21CA000006", 2021, None, 100, "R21", "NEW PLACE", None, "HOUSTON", "TX", US, [], []),
]

LINKS = [
	(1, "R01CA000001"),
	(4, "R01CA000001"),
	(2, "P01HL000002"),
	(6, "P01HL000002"),
	(999, "P01HL000002"),
	(3, "U01CA000003"),
	(1, "ZIACA000005"),
	(1, "R21CA000006"),
]


def make_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(f"CREATE TABLE projects ({COLUMNS})")
		connection.executemany(f"INSERT INTO projects VALUES ({', '.join('?' * 12)})", PROJECTS)
		connection.execute("CREATE TABLE project_publications (pmid BIGINT, core_project_num VARCHAR)")
		connection.executemany("INSERT INTO project_publications VALUES (?, ?)", LINKS)

	return path


@pytest.fixture
def client(tmp_path, client_for):
	folder = tmp_path / "recipients"
	folder.mkdir()

	return client_for(
		settings_for(
			pubmed=make_pubmed(folder / "pubmed.duckdb"),
			mesh=make_mesh(folder / "mesh.duckdb"),
			reporter=make_reporter(folder / "reporter.duckdb"),
		)
	)


def recipients_of(body):
	return [(item["key"], item["name"], item["dollars"], item["projects"]) for item in body["recipients"]]


# Lung's dollars: half of R01 each year (500, 1000), half of P01 (450, paper
# 2 of the two in PubMed), all of U01 (300), Z (200), and R21 (100).
LUNG_TOTAL = 500 + 1000 + 450 + 300 + 200 + 100


def test_organizations_are_told_apart_by_nih_id(client):
	body = client.get(RECIPIENTS, params={"term": "D008175", "by": "organization"}).json()

	# R01's FY2004 year and P01 have no ID, but their name has one elsewhere,
	# so all of them are 111, under its latest name. NEW PLACE has no ID at all.
	assert body["term"] == {"ui": "D008175", "name": "Lung Neoplasms"}
	assert recipients_of(body) == [
		("111", "UNIVERSITY OF X", 1950, 2),
		("222", "UNIV OF TORONTO", 300, 1),
		("name:DIVISION OF BASIC SCIENCES - NCI", "DIVISION OF BASIC SCIENCES - NCI", 200, 1),
		("name:NEW PLACE", "NEW PLACE", 100, 1),
	]
	assert body["recipients"][0] == {
		"key": "111",
		"name": "UNIVERSITY OF X",
		"dollars": 1950,
		"projects": 2,
		"city": "BOSTON",
		"state": "MA",
		"country": "United States",
		"organization": None,
	}
	assert body["recipients"][2]["country"] == "United States"  # NIH's own lab
	assert (body["total"], body["other_total"], body["unknown_total"], body["abroad_total"]) == (LUNG_TOTAL, 0, 0, 0)
	assert (body["start_year"], body["end_year"]) == (2004, 2022)


def test_an_award_without_an_id_takes_its_projects_later_id(client, tmp_path, client_for):
	folder = tmp_path / "renamed"
	folder.mkdir()
	rows = [row if row[0] != "R01CA000001" or row[1] != 2004 else (*row[:5], "OLD NAME OF X", *row[6:]) for row in PROJECTS]
	path = folder / "reporter.duckdb"

	with duckdb.connect(str(path)) as connection:
		connection.execute(f"CREATE TABLE projects ({COLUMNS})")
		connection.executemany(f"INSERT INTO projects VALUES ({', '.join('?' * 12)})", rows)
		connection.execute("CREATE TABLE project_publications (pmid BIGINT, core_project_num VARCHAR)")
		connection.executemany("INSERT INTO project_publications VALUES (?, ?)", LINKS)

	renamed = client_for(settings_for(pubmed=make_pubmed(folder / "pubmed.duckdb"), mesh=make_mesh(folder / "mesh.duckdb"), reporter=path))
	body = renamed.get(RECIPIENTS, params={"term": "D008175", "by": "organization", "limit": 1}).json()

	assert recipients_of(body) == [("111", "UNIVERSITY OF X", 1950, 2)]
	assert (body["other_total"], body["other_recipients"]) == (600, 3)


def test_states(client):
	body = client.get(RECIPIENTS, params={"term": "D008175", "by": "state", "limit": 1}).json()

	# Every state is listed whatever the limit; NIH's own lab has no state, and Toronto is abroad.
	assert recipients_of(body) == [("MA", "Massachusetts", 1950, 2), ("TX", "Texas", 100, 1)]
	assert (body["other_total"], body["unknown_total"], body["abroad_total"]) == (0, 200, 300)


def test_countries(client):
	body = client.get(RECIPIENTS, params={"term": "D008175", "by": "country"}).json()

	assert recipients_of(body) == [("UNITED STATES", "United States", 2250, 4), ("CANADA", "Canada", 300, 1)]
	assert body["unknown_total"] == 0


def test_investigators_share_an_award(client):
	body = client.get(RECIPIENTS, params={"term": "D008175", "by": "investigator"}).json()

	# PI 10: all of FY2004's 500 and half of FY2020's 1000. PI 30: P01 and the Z lab.
	assert recipients_of(body) == [
		("10", "DOE, JANE", 1000, 1),
		("30", "POE, PAT", 650, 2),
		("20", "ROE, R", 500, 1),
		("40", "LOE, L", 300, 1),
	]
	assert body["recipients"][0]["organization"] == "UNIVERSITY OF X"
	assert body["recipients"][1]["organization"] == "DIVISION OF BASIC SCIENCES - NCI"  # PI 30's latest award
	# R21 lists no PI.
	assert body["unknown_total"] == 100


def test_recipients_follow_the_range_and_options(client):
	body = client.get(RECIPIENTS, params={"term": "D008175", "by": "state", "start_year": 2021, "end_year": 2022}).json()

	assert recipients_of(body) == [("TX", "Texas", 100, 1)]
	assert (body["total"], body["unknown_total"], body["abroad_total"]) == (600, 200, 300)

	narrow = client.get(RECIPIENTS, params={"term": "D008175", "by": "country", "include_narrower": "false"}).json()
	# Without narrower terms: paper 2's share is split with Small Cell, and paper 3 is not Lung's.
	assert recipients_of(narrow) == [("UNITED STATES", "United States", 500 + 1000 + 225 + 200 + 100, 4)]


def test_recipients_add_up(client):
	for by in ("organization", "state", "country", "investigator"):
		body = client.get(RECIPIENTS, params={"term": "D009369", "by": by, "limit": 1}).json()
		parts = sum(item["dollars"] for item in body["recipients"]) + body["other_total"] + body["unknown_total"] + body["abroad_total"]

		assert parts == body["total"], by


def test_recipients_bad_requests(client, stores, client_for):
	assert client.get(RECIPIENTS, params={"term": "D008175", "by": "city"}).status_code == 422
	assert client.get(RECIPIENTS, params={"term": "D008175"}).status_code == 422
	assert client.get(RECIPIENTS, params={"term": "D008175", "by": "state", "limit": 0}).status_code == 422
	assert client.get(RECIPIENTS, params={"term": "D008175", "by": "state", "start_year": 2022, "end_year": 2020}).status_code == 422
	assert client.get(RECIPIENTS, params={"term": "D999999", "by": "state"}).status_code == 404
	assert client_for(settings_for(**stores)).get(RECIPIENTS, params={"term": "D008175", "by": "state"}).status_code == 503


def test_investigators_per_year(client):
	body = client.get(INVESTIGATORS, params={"term": "D008175"}).json()
	years = {item["fiscal_year"]: (item["investigators"], item["new_investigators"]) for item in body["years"]}

	# The store starts in FY1999, so new investigators are counted from FY2004.
	assert body["new_from"] == 2004
	assert body["investigators"] == 4
	assert years[2004] == (1, 1)  # PI 10's first award
	assert years[2020] == (3, 1)  # PIs 10, 20 (new), and 30
	assert years[2021] == (0, 0)  # R21 lists no PI
	assert years[2022] == (2, 1)  # 40 is new; 30 is not
	assert (body["start_year"], body["end_year"], len(body["years"])) == (2004, 2022, 19)


def test_investigators_before_new_from_have_no_new_count(client):
	body = client.get(INVESTIGATORS, params={"term": "D008175", "start_year": 2000, "end_year": 2004}).json()

	assert [item["new_investigators"] for item in body["years"]] == [None, None, None, None, 1]


def test_investigators_bad_requests(client, stores, client_for):
	assert client.get(INVESTIGATORS, params={"term": "lung"}).status_code == 422
	assert client.get(INVESTIGATORS, params={"term": "D008175", "start_year": 2022, "end_year": 2020}).status_code == 422
	assert client.get(INVESTIGATORS, params={"term": "D999999"}).status_code == 404
	assert client_for(settings_for(**stores)).get(INVESTIGATORS, params={"term": "D008175"}).status_code == 503
