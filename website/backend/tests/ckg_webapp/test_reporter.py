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
TERM_DOLLARS_BY = "/api/v1/reporter/term-dollars-by"
CANCER_TERM_DOLLARS = "/api/v1/reporter/cancer-term-dollars"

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
# (core project number: fiscal year, total cost, application type, and
# institutes; papers listed):
#
#	R01CA000001: FY2020 1000 new (NCI 1000), FY2021 2000 continuing (NCI 1500,
#	             NIEHS 500); papers 1 (Lung) and 4 (Breast*)
#	P01HL000002: FY2020 900 renewal (NHLBI 600, the rest not recorded), plus a
#	             part with no total; papers 2 (Small Cell* and Lung), 6 (Lung,
#	             the organ), and 999, not in PubMed
#	U01CA000003: FY2022 300 supplement (NCI 300); paper 3 (Adenocarcinoma of
#	             Lung*, only under C08)
#	P30CA000004: FY2025 400 continuing (NCI 400), a center grant; paper 4

LINKED_PROJECTS = [
	("R01CA000001", 2020, None, 1000, "R01", "1", [("NCI", 1000)]),
	("R01CA000001", 2021, None, 2000, "R01", "5", [("NCI", 1500), ("NIEHS", 500)]),
	("P01HL000002", 2020, None, 900, "P01", "2", [("NHLBI", 600)]),
	("P01HL000002", 2020, "0001", None, "P01", "2", [("NHLBI", 100)]),
	("U01CA000003", 2022, None, 300, "U01", "3", [("NCI", 300)]),
	("P30CA000004", 2025, None, 400, "P30", "5", [("NCI", 400)]),
]

LINKS = [
	(1, "R01CA000001"),
	(4, "R01CA000001"),
	(2, "P01HL000002"),
	(6, "P01HL000002"),
	(999, "P01HL000002"),
	(3, "U01CA000003"),
	(4, "P30CA000004"),
]


def make_linked_reporter(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE projects (core_project_num VARCHAR, fiscal_year SMALLINT, subproject_id VARCHAR, total_cost BIGINT, "
			"activity VARCHAR, application_type VARCHAR, funding_ics STRUCT(ic VARCHAR, amount BIGINT)[])"
		)
		connection.executemany(
			"INSERT INTO projects VALUES (?, ?, ?, ?, ?, ?, ?)",
			[(*row[:6], [{"ic": ic, "amount": amount} for ic, amount in row[6]]) for row in LINKED_PROJECTS],
		)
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

	assert breast == {2020: 500, 2021: 1000, 2022: 0, 2023: 0, 2024: 0, 2025: 400}
	# Paper 3 is only under C08, so Neoplasms does not reach it.
	assert neoplasms == {2020: 500 + 450 + 500, 2021: 2000, 2022: 0, 2023: 0, 2024: 0, 2025: 400}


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


def groups_of(body):
	return {group["key"]: dollars_of(group) for group in body["groups"]}


def other_of(body):
	return {item["fiscal_year"]: item["dollars"] for item in body["other_dollars"]}


def test_term_dollars_by_institute(linked):
	body = linked.get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "institute"}).json()

	# Lung gets half of R01, half of P01, and all of U01 (as in term-dollars).
	# P01's 300 with no institute recorded stays in the other dollars.
	assert [group["key"] for group in body["groups"]] == ["NCI", "NHLBI", "NIEHS"]
	assert groups_of(body) == {
		"NCI": {2020: 500, 2021: 750, 2022: 300},
		"NHLBI": {2020: 300, 2021: 0, 2022: 0},
		"NIEHS": {2020: 0, 2021: 250, 2022: 0},
	}
	assert other_of(body) == {2020: 150, 2021: 0, 2022: 0}
	assert (body["total"], body["other_total"], body["other_groups"]) == (2250, 150, 0)


def test_term_dollars_by_kind_and_award(linked):
	kind = linked.get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "kind"}).json()
	award = linked.get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "award"}).json()

	assert [(group["key"], group["name"], group["total"]) for group in kind["groups"]] == [
		("research", "Research Projects", 1500),
		("centers", "Centers and Program Projects", 450),
		("cooperative", "Cooperative Agreements", 300),
	]
	assert [(group["key"], group["total"]) for group in award["groups"]] == [
		("new", 500),
		("renewal", 450),
		("continuing", 1000),
		("other", 300),
	]
	assert kind["other_total"] == award["other_total"] == 0


def test_term_dollars_by_activity_with_a_limit(linked):
	body = linked.get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "activity", "limit": 1}).json()

	assert groups_of(body) == {"R01": {2020: 500, 2021: 1000, 2022: 0}}
	assert other_of(body) == {2020: 450, 2021: 0, 2022: 300}
	assert body["other_groups"] == 2


def test_groups_add_up_to_term_dollars(linked):
	params = {"term": "D008175", "include_narrower": "false", "start_year": 2020, "end_year": 2022}
	whole = dollars_of(linked.get(TERM_DOLLARS, params=params).json())

	assert whole == {2020: 725, 2021: 1000, 2022: 0}

	for by in ("institute", "kind", "activity", "award"):
		body = linked.get(TERM_DOLLARS_BY, params={**params, "by": by}).json()
		sums = {year: other_of(body)[year] + sum(group[year] for group in groups_of(body).values()) for year in whole}

		assert sums == whole, by


def test_term_dollars_by_bad_requests(linked, stores, client_for):
	assert linked.get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "state"}).status_code == 422
	assert linked.get(TERM_DOLLARS_BY, params={"term": "D008175"}).status_code == 422
	assert linked.get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "kind", "limit": 0}).status_code == 422
	assert linked.get(TERM_DOLLARS_BY, params={"term": "D999999", "by": "kind"}).status_code == 404
	assert client_for(settings_for(**stores)).get(TERM_DOLLARS_BY, params={"term": "D008175", "by": "kind"}).status_code == 503


def funding_of(body):
	return {term["ui"]: (term["dollars"], term["papers"]) for term in body["terms"]}


def shares_of(body):
	return {term["ui"]: term["paper_share"] for term in body["terms"]}


def test_cancer_term_dollars(linked):
	body = linked.get(CANCER_TERM_DOLLARS, params={"start_year": 2020, "end_year": 2022, "min_papers": 1}).json()

	# R01's 3000 goes 1500 to each of papers 1 and 4, P01's 900 450 to each of
	# papers 2 and 6, and U01's 300 to paper 3. Papers count from 2020 to 2022,
	# so paper 1 (2019) adds dollars to Lung Neoplasms but not papers.
	assert funding_of(body) == {
		"D009371": (1500 + 450 + 1500, 2),
		"D008175": (1500 + 450 + 300, 2),
		"D001943": (1500, 1),
		"D055752": (225, 1),
	}
	# Paper 2 counts half for Small Cell, as its dollars do, and whole for Lung,
	# which holds both its cancer terms.
	assert shares_of(body) == {"D009371": 2.0, "D008175": 2.0, "D001943": 1.0, "D055752": 0.5}
	assert [term["ui"] for term in body["terms"]] == ["D009371", "D008175", "D001943", "D055752"]
	assert body["all_cancer"] == {
		"ui": "D009369", "name": "Neoplasms", "tree_numbers": ["C04"], "dollars": 3450, "papers": 2, "paper_share": 2.0,
	}
	assert body["terms"][1]["tree_numbers"] == ["C04.588.894.797.520"]
	assert (body["start_year"], body["end_year"], body["include_centers"], body["excluded"]) == (2020, 2022, False, 0)


def test_cancer_term_dollars_match_term_dollars(linked):
	body = linked.get(CANCER_TERM_DOLLARS, params={"start_year": 2020, "end_year": 2025, "min_papers": 1, "include_centers": "true"}).json()
	lung = linked.get(TERM_DOLLARS, params={"term": "D008175", "start_year": 2020, "end_year": 2025}).json()
	breast = linked.get(TERM_DOLLARS, params={"term": "D001943", "start_year": 2020, "end_year": 2025}).json()

	assert funding_of(body)["D008175"][0] == lung["total"]
	assert funding_of(body)["D001943"][0] == breast["total"] == 1500 + 400


def test_center_grants_are_left_out_by_default(linked):
	params = {"start_year": 2020, "end_year": 2025, "min_papers": 1}
	without = linked.get(CANCER_TERM_DOLLARS, params=params).json()
	with_centers = linked.get(CANCER_TERM_DOLLARS, params={**params, "include_centers": "true"}).json()

	assert funding_of(without)["D001943"] == (1500, 1)
	assert funding_of(with_centers)["D001943"] == (1900, 1)


def test_cancer_term_dollars_min_papers(linked):
	body = linked.get(CANCER_TERM_DOLLARS, params={"start_year": 2020, "end_year": 2022, "min_papers": 2}).json()

	assert set(funding_of(body)) == {"D009371", "D008175"}
	assert body["excluded"] == 2


def test_cancer_term_dollars_default_years(linked):
	body = linked.get(CANCER_TERM_DOLLARS).json()

	# term-growth's default recent period for papers up to 2022.
	assert (body["start_year"], body["end_year"]) == (2016, 2020)


def test_cancer_term_dollars_bad_requests(linked, stores, client_for):
	assert linked.get(CANCER_TERM_DOLLARS, params={"start_year": 2022, "end_year": 2020}).status_code == 422
	assert linked.get(CANCER_TERM_DOLLARS, params={"start_year": 2020}).status_code == 422
	assert linked.get(CANCER_TERM_DOLLARS, params={"min_papers": 0}).status_code == 422
	assert client_for(settings_for(**stores)).get(CANCER_TERM_DOLLARS).status_code == 503
