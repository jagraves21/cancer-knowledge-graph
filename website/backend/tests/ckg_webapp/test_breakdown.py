"""The subterm breakdown, on its own small tree.

	C04                        Neoplasms (D009369)
	C04.557                    Neoplasms by Histologic Type (D009370)
	C04.588                    Neoplasms by Site (D009371)
	C04.588.180                Breast Neoplasms (D001943)
	C04.588.894                Thoracic Neoplasms (D013899)
	C04.588.894.309            Heart Neoplasms (D006338)
	C04.588.894.797            Respiratory Tract Neoplasms (D012142)
	C04.588.894.797.520        Lung Neoplasms (D008175), also C08.381.540
	C04.588.894.797.520.109    Small Cell Lung Carcinoma (D055752)
	C08.381.540.200            Adenocarcinoma of Lung (D000077192), only under C08

Papers (PMID: year, MeSH with * for major):

	1: 2020, Lung
	2: 2020, Heart*, Lung*       (in two subterms of Thoracic Neoplasms)
	3: 2021, Thoracic*           (the term itself only: unspecified)
	4: 2021, Adenocarcinoma of Lung*   (outside the Thoracic branch)
	5: 2021, Small Cell*
	6: 2022, Breast*
	7: no year, Heart*
"""

import pytest

from .conftest import settings_for


BREAKDOWN = "/api/v1/pubmed/subterm-counts"

DESCRIPTORS = [
	("D009369", "Neoplasms", ["C04"]),
	("D009370", "Neoplasms by Histologic Type", ["C04.557"]),
	("D009371", "Neoplasms by Site", ["C04.588"]),
	("D001943", "Breast Neoplasms", ["C04.588.180"]),
	("D013899", "Thoracic Neoplasms", ["C04.588.894"]),
	("D006338", "Heart Neoplasms", ["C04.588.894.309"]),
	("D012142", "Respiratory Tract Neoplasms", ["C04.588.894.797"]),
	("D008175", "Lung Neoplasms", ["C04.588.894.797.520", "C08.381.540"]),
	("D055752", "Small Cell Lung Carcinoma", ["C04.588.894.797.520.109"]),
	("D000077192", "Adenocarcinoma of Lung", ["C08.381.540.200"]),
]

ARTICLES = [
	(1, 2020, [("D008175", False)]),
	(2, 2020, [("D006338", True), ("D008175", True)]),
	(3, 2021, [("D013899", True)]),
	(4, 2021, [("D000077192", True)]),
	(5, 2021, [("D055752", True)]),
	(6, 2022, [("D001943", True)]),
	(7, None, [("D006338", True)]),
]


@pytest.fixture
def client(tmp_path, client_for):
	import duckdb

	pubmed = tmp_path / "pubmed.duckdb"
	mesh = tmp_path / "mesh.duckdb"

	with duckdb.connect(str(pubmed)) as connection:
		connection.execute("CREATE TABLE articles (pmid BIGINT PRIMARY KEY, year SMALLINT, journal VARCHAR)")
		connection.execute("CREATE TABLE article_mesh (pmid BIGINT, ui VARCHAR, major BOOLEAN)")

		for pmid, year, headings in ARTICLES:
			connection.execute("INSERT INTO articles VALUES (?, ?, 'J')", [pmid, year])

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
	return {series["name"]: series for series in body["subterms"]}


def full(series):
	return [(item["year"], item["papers"]) for item in series["counts"]]


def fractional(series):
	return [(item["year"], item["fractional"]) for item in series["counts"]]


def test_term_counts_its_whole_branch(client):
	body = client.get(BREAKDOWN, params={"term": "D013899"}).json()

	assert body["term"] == {"ui": "D013899", "name": "Thoracic Neoplasms"}
	assert [item["name"] for item in body["ancestors"]] == ["Neoplasms", "Neoplasms by Site"]
	# PMID 4 is outside the branch, PMID 6 is Breast, PMID 7 has no year.
	assert (body["start_year"], body["end_year"]) == (2020, 2021)
	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2020, 2), (2021, 2)]
	assert body["total"] == 4


def test_full_counting_counts_a_paper_in_every_subterm(client):
	body = client.get(BREAKDOWN, params={"term": "D013899"}).json()
	subterms = by_name(body)

	assert body["subterm_count"] == 2
	# Most papers first.
	assert [series["name"] for series in body["subterms"]] == ["Respiratory Tract Neoplasms", "Heart Neoplasms"]
	assert full(subterms["Respiratory Tract Neoplasms"]) == [(2020, 2), (2021, 1)]
	assert full(subterms["Heart Neoplasms"]) == [(2020, 1), (2021, 0)]
	assert subterms["Respiratory Tract Neoplasms"]["has_subterms"] is True
	assert subterms["Heart Neoplasms"]["has_subterms"] is False


def test_fractional_counting_adds_up_to_the_term(client):
	body = client.get(BREAKDOWN, params={"term": "D013899"}).json()
	subterms = by_name(body)

	# PMID 2 is in both subterms: half each.
	assert fractional(subterms["Respiratory Tract Neoplasms"]) == [(2020, 1.5), (2021, 1.0)]
	assert fractional(subterms["Heart Neoplasms"]) == [(2020, 0.5), (2021, 0.0)]
	assert full(body["unspecified"]) == [(2020, 0), (2021, 1)]

	for index, item in enumerate(body["counts"]):
		parts = [series["counts"][index]["fractional"] for series in body["subterms"]]
		parts.append(body["unspecified"]["counts"][index]["fractional"])

		assert sum(parts) == pytest.approx(item["papers"])


def test_overlap(client):
	assert client.get(BREAKDOWN, params={"term": "D013899"}).json()["overlap"] == {"in_subterms": 3, "in_several": 1}


def test_major_topic_only(client):
	body = client.get(BREAKDOWN, params={"term": "D013899", "major_only": "true"}).json()
	subterms = by_name(body)

	# PMID 1 mentions Lung only as a minor topic.
	assert body["major_only"] is True
	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2020, 1), (2021, 2)]
	assert full(subterms["Respiratory Tract Neoplasms"]) == [(2020, 1), (2021, 1)]


def test_limit_groups_the_rest(client):
	body = client.get(BREAKDOWN, params={"term": "D013899", "limit": 1}).json()

	assert [series["name"] for series in body["subterms"]] == ["Respiratory Tract Neoplasms"]
	assert body["other"]["name"] == "Other subterms (1)"
	assert body["other"]["ui"] is None
	assert full(body["other"]) == [(2020, 1), (2021, 0)]
	assert client.get(BREAKDOWN, params={"term": "D013899"}).json()["other"] is None


def test_a_term_in_two_branches_breaks_down_in_both(client):
	body = client.get(BREAKDOWN, params={"term": "D008175"}).json()

	# Small Cell is below Lung in C04, Adenocarcinoma of Lung in C08.
	assert set(by_name(body)) == {"Small Cell Lung Carcinoma", "Adenocarcinoma of Lung"}
	assert [item["name"] for item in body["ancestors"]] == [
		"Neoplasms",
		"Neoplasms by Site",
		"Thoracic Neoplasms",
		"Respiratory Tract Neoplasms",
	]
	assert body["total"] == 4


def test_a_subterm_counts_only_within_the_branch(client):
	# Respiratory Tract's branch has no C08 part, so Adenocarcinoma of Lung (PMID 4) is not in it,
	# though Lung Neoplasms counts it on its own.
	body = client.get(BREAKDOWN, params={"term": "D012142"}).json()

	assert full(by_name(body)["Lung Neoplasms"]) == [(2020, 2), (2021, 1)]


def test_term_without_subterms(client):
	body = client.get(BREAKDOWN, params={"term": "D001943"}).json()

	assert body["subterm_count"] == 0
	assert body["subterms"] == []
	assert full(body["unspecified"]) == [(2022, 1)]


def test_year_range_fills_zeros(client):
	body = client.get(BREAKDOWN, params={"term": "D013899", "start_year": 2019, "end_year": 2020}).json()

	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2019, 0), (2020, 2)]
	assert full(by_name(body)["Heart Neoplasms"]) == [(2019, 0), (2020, 1)]


def test_errors(client):
	assert client.get(BREAKDOWN, params={"term": "D999999"}).status_code == 404
	assert client.get(BREAKDOWN, params={"term": "lung"}).status_code == 422
	assert client.get(BREAKDOWN).status_code == 422
	assert client.get(BREAKDOWN, params={"term": "D013899", "limit": 0}).status_code == 422
	assert client.get(BREAKDOWN, params={"term": "D013899", "start_year": 2021, "end_year": 2020}).status_code == 422
