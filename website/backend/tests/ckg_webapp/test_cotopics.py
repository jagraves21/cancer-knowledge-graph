"""The drugs and techniques studied with a term, on its own small tree.

	C04.588.180                Breast Neoplasms (D001943)
	C04.588.894.797.520        Lung Neoplasms (D008175)
	C04.588.894.797.520.109    Small Cell Lung Carcinoma (D055752)
	A04.411                    Lung (D008168), an organ
	D01.210.375                Cisplatin (D002945)
	D02.455.326                Paclitaxel (D017239)
	D03.633.100                Etoposide (D005047)
	E02.815                    Radiotherapy (D011878)

Papers (PMID: year, MeSH with * for major):

	1: 2020, Lung, Cisplatin, Radiotherapy
	2: 2020, Lung*, Cisplatin, Paclitaxel
	3: 2021, Small Cell*, Cisplatin, Etoposide
	4: 2021, Lung, Lung (organ)
	5: 2022, Breast*, Paclitaxel
	6: no year, Lung, Cisplatin
	7: 2023, Lung, Paclitaxel, Radiotherapy
"""

import pytest

from .conftest import settings_for


CO_TOPICS = "/api/v1/pubmed/co-topics"

DESCRIPTORS = [
	("D001943", "Breast Neoplasms", ["C04.588.180"]),
	("D008175", "Lung Neoplasms", ["C04.588.894.797.520"]),
	("D055752", "Small Cell Lung Carcinoma", ["C04.588.894.797.520.109"]),
	("D008168", "Lung", ["A04.411"]),
	("D002945", "Cisplatin", ["D01.210.375"]),
	("D017239", "Paclitaxel", ["D02.455.326"]),
	("D005047", "Etoposide", ["D03.633.100"]),
	("D011878", "Radiotherapy", ["E02.815"]),
]

ARTICLES = [
	(1, 2020, [("D008175", False), ("D002945", False), ("D011878", False)]),
	(2, 2020, [("D008175", True), ("D002945", False), ("D017239", False)]),
	(3, 2021, [("D055752", True), ("D002945", False), ("D005047", False)]),
	(4, 2021, [("D008175", False), ("D008168", False)]),
	(5, 2022, [("D001943", True), ("D017239", False)]),
	(6, None, [("D008175", False), ("D002945", False)]),
	(7, 2023, [("D008175", False), ("D017239", False), ("D011878", False)]),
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
	return {topic["name"]: [(item["year"], item["papers"]) for item in topic["counts"]] for topic in body["topics"]}


def test_drugs_studied_with_a_term(client):
	body = client.get(CO_TOPICS, params={"term": "D008175"}).json()

	assert body["term"] == {"ui": "D008175", "name": "Lung Neoplasms"}
	assert (body["branch"], body["branch_name"]) == ("D", "Chemicals and Drugs")
	# PMID 5 is Breast, PMID 6 has no year; 2022 has no Lung papers but is listed.
	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2020, 2), (2021, 2), (2022, 0), (2023, 1)]
	assert body["total"] == 5
	# PMID 4 has no drug: an organ is in A, not D.
	assert body["with_topic"] == 4
	# Most papers first.
	assert [topic["name"] for topic in body["topics"]] == ["Cisplatin", "Paclitaxel", "Etoposide"]
	assert by_name(body)["Cisplatin"] == [(2020, 2), (2021, 1), (2022, 0), (2023, 0)]
	assert by_name(body)["Paclitaxel"] == [(2020, 1), (2021, 0), (2022, 0), (2023, 1)]
	assert [topic["total"] for topic in body["topics"]] == [3, 2, 1]


def test_techniques(client):
	body = client.get(CO_TOPICS, params={"term": "D008175", "branch": "E"}).json()

	assert body["branch_name"] == "Analytical, Diagnostic and Therapeutic Techniques, and Equipment"
	assert by_name(body) == {"Radiotherapy": [(2020, 1), (2021, 0), (2022, 0), (2023, 1)]}
	assert body["with_topic"] == 2


def test_limit(client):
	body = client.get(CO_TOPICS, params={"term": "D008175", "limit": 2}).json()

	assert [topic["name"] for topic in body["topics"]] == ["Cisplatin", "Paclitaxel"]


def test_without_narrower_terms(client):
	body = client.get(CO_TOPICS, params={"term": "D008175", "include_narrower": "false"}).json()

	# PMID 3 is indexed with Small Cell only.
	assert "Etoposide" not in by_name(body)
	assert body["topics"][0]["total"] == 2


def test_major_only_applies_to_the_term(client):
	body = client.get(CO_TOPICS, params={"term": "D008175", "major_only": "true"}).json()

	# PMIDs 2 and 3; their drugs count though none is a major topic.
	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2020, 1), (2021, 1)]
	assert by_name(body) == {
		"Cisplatin": [(2020, 1), (2021, 1)],
		"Etoposide": [(2020, 0), (2021, 1)],
		"Paclitaxel": [(2020, 1), (2021, 0)],
	}


def test_a_range_without_papers(client):
	body = client.get(CO_TOPICS, params={"term": "D008175", "start_year": 2022, "end_year": 2022}).json()

	assert [(item["year"], item["papers"]) for item in body["counts"]] == [(2022, 0)]
	assert (body["total"], body["with_topic"], body["topics"]) == (0, 0, [])


@pytest.mark.parametrize(
	("params", "status"),
	[
		({"term": "D999999"}, 404),
		({"term": "lung"}, 422),
		({"term": "D008175", "branch": "C"}, 422),
		({"term": "D008175", "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D008175", "limit": 0}, 422),
		({}, 422),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(CO_TOPICS, params=params).status_code == status
