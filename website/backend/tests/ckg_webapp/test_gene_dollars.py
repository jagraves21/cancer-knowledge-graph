"""NIH's dollars for the genes tied to a term, traced through papers of a few years.

Papers (PMID: year, MeSH; what PubTator3 ties together):

	1 to 10: 2010, Lung; Lung and EGFR
	11: 2010, Lung and Breast; Lung and EGFR, Lung and TP53, Breast and ERBB2
	12: 2014, Lung; Lung and EGFR
	13: 2009, Lung; Lung and EGFR
	14: 2010, Lung, the organ; Lung Neoplasms and EGFR

Projects (core project number: fiscal year, total cost; papers listed):

	R01A: FY2008 1100, FY2011 700, FY2013 50, and FY2010 with a part of 999; papers 1 to 11 and 12
	R01B: FY2009 300; papers 13, 14, and 11
	R01C: FY2010 5000; no papers
"""

import duckdb
import pytest

from .conftest import make_mesh, settings_for
from .test_genes import BREAST, EGFR, ERBB2, LUNG, NEOPLASMS, TP53, make_pubtator3


GENE_DOLLARS = "/api/v1/genes/gene-dollars"

PAPERS = [
	*[(pmid, 2010, [LUNG], [(LUNG, EGFR)]) for pmid in range(1, 11)],
	(11, 2010, [LUNG, BREAST], [(LUNG, EGFR), (LUNG, TP53), (BREAST, ERBB2)]),
	(12, 2014, [LUNG], [(LUNG, EGFR)]),
	(13, 2009, [LUNG], [(LUNG, EGFR)]),
	(14, 2010, ["D008168"], [(LUNG, EGFR)]),
]

PROJECTS = [
	("R01A", 2008, None, 1100, "Old Title"),
	("R01A", 2010, "0001", 999, "A Part"),
	("R01A", 2011, None, 700, "New Title"),
	("R01A", 2013, None, 50, "New Title"),
	("R01B", 2009, None, 300, "Other"),
	("R01C", 2010, None, 5000, "No Papers"),
]

LINKS = [*[(pmid, "R01A") for pmid in range(1, 13)], (11, "R01B"), (13, "R01B"), (14, "R01B")]


@pytest.fixture
def paths(tmp_path):
	pubmed = tmp_path / "pubmed.duckdb"
	reporter = tmp_path / "reporter.duckdb"
	pubtator3 = make_pubtator3(tmp_path / "pubtator3.duckdb")

	with duckdb.connect(str(pubmed)) as connection:
		connection.execute("CREATE TABLE articles (pmid BIGINT, year SMALLINT, journal VARCHAR)")
		connection.execute("CREATE TABLE article_mesh (pmid BIGINT, ui VARCHAR, major BOOLEAN)")
		connection.executemany("INSERT INTO articles VALUES (?, ?, 'J')", [(pmid, year) for pmid, year, _, _ in PAPERS])
		connection.executemany("INSERT INTO article_mesh VALUES (?, ?, ?)", [(pmid, ui, ui == LUNG) for pmid, _, uis, _ in PAPERS for ui in uis])

	with duckdb.connect(str(pubtator3)) as connection:
		connection.execute("DELETE FROM relations")
		connection.executemany(
			"INSERT INTO relations VALUES (?, 'associate', 'Disease', ?, 'Gene', ?)",
			[(pmid, cancer, gene) for pmid, _, _, ties in PAPERS for cancer, gene in ties],
		)

	with duckdb.connect(str(reporter)) as connection:
		connection.execute("CREATE TABLE projects (core_project_num VARCHAR, fiscal_year SMALLINT, subproject_id VARCHAR, total_cost BIGINT, title VARCHAR)")
		connection.execute("CREATE TABLE project_publications (pmid BIGINT, core_project_num VARCHAR)")
		connection.executemany("INSERT INTO projects VALUES (?, ?, ?, ?, ?)", PROJECTS)
		connection.executemany("INSERT INTO project_publications VALUES (?, ?)", LINKS)

	return {"pubmed": pubmed, "mesh": make_mesh(tmp_path / "mesh.duckdb"), "pubtator3": pubtator3, "reporter": reporter}


@pytest.fixture
def client(paths, client_for):
	return client_for(settings_for(**paths))


def dollars(client, *genes, term=LUNG, **params):
	body = client.get(GENE_DOLLARS, params={"term": term, "gene": list(genes), **params}).json()
	return body, {gene["symbol"]: gene for gene in body["genes"]}


def by_year(gene):
	return {item["fiscal_year"]: item["dollars"] for item in gene["dollars"]}


def test_shares_each_years_dollars_among_the_papers_that_followed(client):
	body, found = dollars(client, EGFR)

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["start_year"], body["end_year"], body["min_papers"]) == (2008, 2013, 10)
	assert by_year(found["EGFR"]) == {
		# FY2008's 1100 goes to the 11 papers of 2008 to 2011, 100 each. Paper 11's
		# goes half to lung cancer, and half of that to EGFR.
		2008: 1025,
		# FY2009's 300 goes to papers 11, 13, and 14, and 14 is on no cancer.
		2009: 125,
		2010: 0,  # A part of a center grant is in its parent's dollars, and a project without papers has none to give.
		2011: 700,  # Only paper 12 is from 2011 to 2014.
		2013: 50,
	}
	assert found["EGFR"]["total"] == 1900
	assert found["EGFR"]["papers"] == 13


def test_names_the_project_with_the_most_dollars(client):
	top = dollars(client, EGFR)[1]["EGFR"]["top_project"]

	assert top == {"core_project_num": "R01A", "title": "New Title", "share": round(1775 / 1900, 4)}
	assert dollars(client, EGFR, start_year=2009, end_year=2009)[1]["EGFR"]["top_project"]["core_project_num"] == "R01B"


def test_too_few_papers_give_no_dollars(client):
	body, found = dollars(client, TP53, EGFR, TP53)

	assert [gene["symbol"] for gene in body["genes"]] == ["TP53", "EGFR"]
	assert (found["TP53"]["papers"], found["TP53"]["total"], found["TP53"]["dollars"], found["TP53"]["top_project"]) == (1, None, None, None)


def test_follows_the_filters(client):
	body, found = dollars(client, EGFR, start_year=2009, end_year=2011)

	# The papers that share a year's dollars can be from after the last year asked for.
	assert by_year(found["EGFR"]) == {2009: 125, 2010: 0, 2011: 700}
	assert found["EGFR"]["papers"] == 13
	# With major topics only, paper 11 is on lung cancer alone.
	assert by_year(dollars(client, EGFR, major_only=True)[1]["EGFR"])[2008] == 1050
	# All of paper 11 is on Neoplasms, whose three genes share it.
	assert by_year(dollars(client, EGFR, term=NEOPLASMS)[1]["EGFR"])[2008] == 1033
	assert dollars(client, EGFR, term=NEOPLASMS, include_narrower=False)[1]["EGFR"]["papers"] == 0


def test_years_without_nih_records(client):
	body, found = dollars(client, EGFR, start_year=1990, end_year=1995)

	assert (body["start_year"], body["end_year"]) == (None, None)
	assert (found["EGFR"]["total"], found["EGFR"]["dollars"], found["EGFR"]["top_project"]) == (0, [], None)


@pytest.mark.parametrize(
	("params", "status"),
	[
		({"gene": EGFR}, 422),
		({"term": LUNG}, 422),
		({"term": LUNG, "gene": "EGFR"}, 422),
		({"term": LUNG, "gene": [EGFR] * 51}, 422),
		({"term": LUNG, "gene": EGFR, "start_year": 2012, "end_year": 2010}, 422),
		({"term": "D999999", "gene": EGFR}, 404),
		({"term": LUNG, "gene": "999"}, 404),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(GENE_DOLLARS, params=params).status_code == status


def test_needs_the_reporter_store(paths, client_for):
	del paths["reporter"]
	response = client_for(settings_for(**paths)).get(GENE_DOLLARS, params={"term": LUNG, "gene": EGFR})

	assert response.status_code == 503
	assert "reporter" in response.json()["detail"]
