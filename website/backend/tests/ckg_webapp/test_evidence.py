"""The evidence pipeline: a term's papers per year by publication type group.

	C04.588.894.797.520        Lung Neoplasms (D008175)
	C04.588.894.797.520.109    Small Cell Lung Carcinoma (D055752)
	C04.588.180                Breast Neoplasms (D001943)

Papers (PMID: year, MeSH with * for major, publication types):

	1: 2020, Lung, Randomized Controlled Trial + Clinical Trial, Phase III
	2: 2020, Lung*, Case Reports
	3: 2021, Small Cell*, Meta-Analysis + Review
	4: 2021, Lung, no types
	5: 2021, Lung, Journal Article (in no group)
	6: 2021, Breast*, Review
	7: no year, Lung*, Review
	8: 2023, Lung*, Clinical Trial
"""

import pytest

from .conftest import settings_for


EVIDENCE = "/api/v1/pubmed/publication-types-per-year"

DESCRIPTORS = [
	("D009369", "Neoplasms", ["C04"]),
	("D001943", "Breast Neoplasms", ["C04.588.180"]),
	("D008175", "Lung Neoplasms", ["C04.588.894.797.520"]),
	("D055752", "Small Cell Lung Carcinoma", ["C04.588.894.797.520.109"]),
]

TYPES = {
	"D016449": "Randomized Controlled Trial",
	"D017428": "Clinical Trial, Phase III",
	"D002363": "Case Reports",
	"D017418": "Meta-Analysis",
	"D016454": "Review",
	"D016428": "Journal Article",
	"D016430": "Clinical Trial",
}

ARTICLES = [
	(1, 2020, [("D008175", False)], ["D016449", "D017428"]),
	(2, 2020, [("D008175", True)], ["D002363"]),
	(3, 2021, [("D055752", True)], ["D017418", "D016454"]),
	(4, 2021, [("D008175", False)], []),
	(5, 2021, [("D008175", False)], ["D016428"]),
	(6, 2021, [("D001943", True)], ["D016454"]),
	(7, None, [("D008175", True)], ["D016454"]),
	(8, 2023, [("D008175", True)], ["D016430"]),
]


@pytest.fixture
def client(tmp_path, client_for):
	import duckdb

	pubmed = tmp_path / "pubmed.duckdb"
	mesh = tmp_path / "mesh.duckdb"

	with duckdb.connect(str(pubmed)) as connection:
		connection.execute(
			"CREATE TABLE articles (pmid BIGINT PRIMARY KEY, year SMALLINT, journal VARCHAR, publication_types VARCHAR[])"
		)
		connection.execute("CREATE TABLE article_mesh (pmid BIGINT, ui VARCHAR, major BOOLEAN)")

		for pmid, year, headings, types in ARTICLES:
			connection.execute("INSERT INTO articles VALUES (?, ?, 'J', ?)", [pmid, year, types])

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

		for ui, name in TYPES.items():
			connection.execute("INSERT INTO descriptors VALUES (?, ?, '2')", [ui, name])

	return client_for(settings_for(pubmed=pubmed, mesh=mesh))


def by_id(body):
	return {group["id"]: [(item["year"], item["papers"]) for item in group["counts"]] for group in body["groups"]}


def test_each_paper_counts_once_in_its_strongest_group(client):
	body = client.get(EVIDENCE, params={"term": "D008175"}).json()
	groups = by_id(body)

	assert body["term"] == {"ui": "D008175", "name": "Lung Neoplasms"}
	# PMID 6 is Breast, PMID 7 has no year; 2022 has no papers but is listed.
	assert (body["start_year"], body["end_year"]) == (2020, 2023)
	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2020, 2), (2021, 3), (2022, 0), (2023, 1)]
	assert body["total"] == 6
	# A phase III RCT counts as phase III, not also as randomized.
	assert groups["phase-3"] == [(2020, 1), (2021, 0), (2022, 0), (2023, 0)]
	assert groups["randomized"] == [(2020, 0), (2021, 0), (2022, 0), (2023, 0)]
	assert groups["case-reports"] == [(2020, 1), (2021, 0), (2022, 0), (2023, 0)]
	# A meta-analysis that is also a review counts as a meta-analysis.
	assert groups["meta-analyses"] == [(2020, 0), (2021, 1), (2022, 0), (2023, 0)]
	assert groups["reviews"] == [(2020, 0), (2021, 0), (2022, 0), (2023, 0)]
	assert groups["other-trials"] == [(2020, 0), (2021, 0), (2022, 0), (2023, 1)]
	# No types, or only types in no group.
	assert groups["other"] == [(2020, 0), (2021, 2), (2022, 0), (2023, 0)]


def test_groups_add_up_to_the_term(client):
	body = client.get(EVIDENCE, params={"term": "D008175"}).json()

	assert sum(group["total"] for group in body["groups"]) == body["total"]

	for index, item in enumerate(body["counts"]):
		assert sum(group["counts"][index]["papers"] for group in body["groups"]) == item["papers"]


def test_groups_come_in_priority_order(client):
	body = client.get(EVIDENCE, params={"term": "D008175"}).json()

	assert [group["id"] for group in body["groups"]] == [
		"meta-analyses",
		"phase-4",
		"phase-3",
		"phase-2",
		"phase-1",
		"randomized",
		"other-trials",
		"reviews",
		"case-reports",
		"other",
	]
	assert body["groups"][-1]["types"] == []
	assert "Clinical Trial, Phase III" in body["groups"][2]["types"]


def test_without_narrower_terms(client):
	body = client.get(EVIDENCE, params={"term": "D008175", "include_narrower": "false"}).json()

	assert body["include_narrower"] is False
	# PMID 3 is indexed with Small Cell only.
	assert by_id(body)["meta-analyses"] == [(2020, 0), (2021, 0), (2022, 0), (2023, 0)]
	assert body["total"] == 5


def test_major_only(client):
	body = client.get(EVIDENCE, params={"term": "D008175", "major_only": "true"}).json()

	assert body["major_only"] is True
	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2020, 1), (2021, 1), (2022, 0), (2023, 1)]


def test_year_range_includes_empty_years(client):
	body = client.get(EVIDENCE, params={"term": "D008175", "start_year": 2019, "end_year": 2021}).json()

	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2019, 0), (2020, 2), (2021, 3)]


def test_term_without_papers(client):
	body = client.get(EVIDENCE, params={"term": "D009369", "include_narrower": "false"}).json()

	assert (body["start_year"], body["end_year"], body["total"]) == (None, None, 0)
	assert body["counts"] == []
	assert all(group["counts"] == [] for group in body["groups"])


@pytest.mark.parametrize(
	("params", "status"),
	[
		({"term": "D999999"}, 404),
		({"term": "lung"}, 422),
		({"term": "D008175", "start_year": 2022, "end_year": 2020}, 422),
		({}, 422),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(EVIDENCE, params=params).status_code == status
