"""The treatments tested in a term's clinical trials, on its own small tree.

	C04.588.894.797.520        Lung Neoplasms (D008175)
	C04.588.894.797.520.109    Small Cell Lung Carcinoma (D055752)
	D01.210.375                Cisplatin (D002945)
	E02.815                    Radiotherapy (D011878)
	N04.761.789.900            Standard of Care (D059039)

Pembrolizumab (C582435) is a supplementary concept, in no tree. Trials
(NCT ID: start, condition, treatments), all interventional:

	1: 2020, Lung, Cisplatin, Radiotherapy
	2: 2020, Small Cell Lung, Cisplatin, pembrolizumab
	3: 2022, Lung, pembrolizumab, Standard of Care
	4: 2022, Lung, no treatments with MeSH terms
	5: 2022, no condition with a MeSH term, Cisplatin
"""

import duckdb
import pytest

from .conftest import settings_for


TERM_TREATMENTS = "/api/v1/clinicaltrials/term-treatments"

LUNG = "D008175"

DESCRIPTORS = [
	(LUNG, "Lung Neoplasms", "C04.588.894.797.520"),
	("D055752", "Small Cell Lung Carcinoma", "C04.588.894.797.520.109"),
	("D002945", "Cisplatin", "D01.210.375"),
	("D011878", "Radiotherapy", "E02.815"),
	("D059039", "Standard of Care", "N04.761.789.900"),
]

CISPLATIN = ("D002945", "Cisplatin (Old Name)")
PEMBROLIZUMAB = ("C582435", "pembrolizumab")
RADIOTHERAPY = ("D011878", "Radiotherapy")

TRIALS = [
	("NCT00000001", 2020, LUNG, [CISPLATIN, RADIOTHERAPY]),
	("NCT00000002", 2020, "D055752", [CISPLATIN, PEMBROLIZUMAB]),
	("NCT00000003", 2022, LUNG, [PEMBROLIZUMAB, ("D059039", "Standard of Care")]),
	("NCT00000004", 2022, LUNG, []),
	("NCT00000005", 2022, None, [CISPLATIN]),
]


@pytest.fixture
def client(tmp_path, client_for):
	mesh = tmp_path / "mesh.duckdb"
	trials = tmp_path / "clinicaltrials.duckdb"

	with duckdb.connect(str(mesh)) as connection:
		connection.execute("CREATE TABLE descriptors (ui VARCHAR PRIMARY KEY, name VARCHAR, descriptor_class VARCHAR)")
		connection.execute("CREATE TABLE tree_numbers (ui VARCHAR, tree_number VARCHAR, parent VARCHAR)")

		for ui, name, number in DESCRIPTORS:
			connection.execute("INSERT INTO descriptors VALUES (?, ?, '1')", [ui, name])
			connection.execute("INSERT INTO tree_numbers VALUES (?, ?, ?)", [ui, number, number.rpartition(".")[0]])

	with duckdb.connect(str(trials)) as connection:
		connection.execute(
			"CREATE TABLE trials (nct_id VARCHAR, study_type VARCHAR, start_date DATE, last_updated DATE, "
			"phases VARCHAR[], status VARCHAR, lead_sponsor_class VARCHAR)"
		)
		connection.execute("CREATE TABLE trial_mesh (nct_id VARCHAR, ui VARCHAR, name VARCHAR, kind VARCHAR)")

		for nct_id, year, condition, treatments in TRIALS:
			connection.execute(
				"INSERT INTO trials VALUES (?, 'INTERVENTIONAL', make_date(?, 3, 1), '2026-12-22', NULL, NULL, NULL)", [nct_id, year]
			)

			if condition:
				connection.execute("INSERT INTO trial_mesh VALUES (?, ?, 'T', 'condition')", [nct_id, condition])

			for ui, name in treatments:
				connection.execute("INSERT INTO trial_mesh VALUES (?, ?, ?, 'intervention')", [nct_id, ui, name])

	return client_for(settings_for(mesh=mesh, clinicaltrials=trials))


def get(client, **params):
	body = client.get(TERM_TREATMENTS, params={"term": LUNG, **params}).json()
	return body, {item["name"]: [count["trials"] for count in item["counts"]] for item in body["treatments"]}


def test_drugs_include_new_ones_in_no_tree(client):
	body, treatments = get(client)

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["branch"], body["branch_name"]) == ("D", "Chemicals and Drugs")
	assert (body["start_year"], body["end_year"], body["provisional_from"]) == (2020, 2022, 2025)
	assert (body["total"], body["with_treatment"]) == (4, 3)
	assert [count["trials"] for count in body["counts"]] == [2, 0, 2]
	# The name is MeSH's, not the one on the trial.
	assert treatments == {"Cisplatin": [2, 0, 0], "pembrolizumab": [1, 0, 1]}
	assert [(item["ui"], item["total"]) for item in body["treatments"]] == [("D002945", 2), ("C582435", 2)]


def test_techniques(client):
	body, treatments = get(client, branch="E")

	assert (body["total"], body["with_treatment"]) == (4, 1)
	assert treatments == {"Radiotherapy": [1, 0, 0]}


def test_follows_the_filters_and_the_limit(client):
	assert get(client, include_narrower=False)[1] == {"Cisplatin": [1, 0, 0], "pembrolizumab": [0, 0, 1]}
	assert get(client, start_year=2021, end_year=2022)[1] == {"pembrolizumab": [0, 1]}
	assert list(get(client, limit=1)[1]) == ["Cisplatin"]


def test_a_range_without_trials(client):
	body, treatments = get(client, start_year=2010, end_year=2011)

	assert (body["total"], body["with_treatment"], treatments) == (0, 0, {})


@pytest.mark.parametrize(
	("params", "status"),
	[
		({}, 422),
		({"term": "lung"}, 422),
		({"term": LUNG, "branch": "N"}, 422),
		({"term": LUNG, "limit": 0}, 422),
		({"term": LUNG, "limit": 51}, 422),
		({"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999"}, 404),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(TERM_TREATMENTS, params=params).status_code == status


def test_needs_the_trials_store(stores, client_for):
	assert client_for(settings_for(**stores)).get(TERM_TREATMENTS, params={"term": LUNG}).status_code == 503
