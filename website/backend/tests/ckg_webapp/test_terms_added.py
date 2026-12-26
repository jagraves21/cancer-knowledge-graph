"""When each cancer term was added to MeSH, on the shared stores (see conftest.py)."""

import duckdb

from .conftest import settings_for


ADDED = "/api/v1/pubmed/terms-added"


def test_cancer_terms_have_their_year_and_their_oldest_narrower_term(client):
	terms = client.get(ADDED).json()["terms"]

	# Lung is not a cancer term, and Adenocarcinoma of Lung is not under C04 here.
	assert {term["ui"]: (term["year"], term["oldest_narrower"]) for term in terms} == {
		"D001943": (1966, None),
		"D008175": (1966, 2014),
		"D009369": (1966, 1966),
		"D009371": (1998, 1966),
		"D055752": (2014, None),
	}
	assert terms[-1]["name"] == "Small Cell Lung Carcinoma"


def test_needs_only_the_mesh_store(stores, client_for):
	client = client_for(settings_for(mesh=stores["mesh"]))

	assert client.get(ADDED).status_code == 200


def test_an_older_mesh_build_says_to_build_it_again(stores, client_for):
	with duckdb.connect(str(stores["mesh"])) as connection:
		connection.execute("ALTER TABLE descriptors DROP COLUMN year_introduced")

	response = client_for(settings_for(**stores)).get(ADDED)

	assert response.status_code == 503
	assert "Build MeSH again" in response.json()["detail"]
