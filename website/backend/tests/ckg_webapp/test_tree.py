"""The tree viewer's routes, on the shared stores (see conftest.py).

The shared tree leaves out some levels (there is no C04.588.894), so a
place whose parent is missing is not anyone's child, and a missing level
is left out of a path.
"""

import pytest

from .conftest import settings_for


CHILDREN = "/api/v1/pubmed/tree/children"
BRANCH = "/api/v1/pubmed/tree/branch"
LOCATIONS = "/api/v1/pubmed/tree/locations"


@pytest.fixture
def client(stores, client_for):
	return client_for(settings_for(**stores))


def test_children_of_the_top_of_the_cancer_tree(client):
	body = client.get(CHILDREN).json()

	assert body["parent"] == {"tree_number": "C04", "ui": "D009369", "name": "Neoplasms"}
	assert body["ancestors"] == []
	# Neoplasms by Site counts Breast, Lung, and Small Cell (PMIDs 1, 2, 4, 5), not Adenocarcinoma of Lung.
	assert body["children"] == [
		{
			"tree_number": "C04.588",
			"ui": "D009371",
			"name": "Neoplasms by Site",
			"child_count": 1,
			"papers": 4,
			"tree_numbers": ["C04.588"],
		}
	]


def test_children_in_another_branch(client):
	body = client.get(CHILDREN, params={"parent": "C08.381.540"}).json()

	assert body["parent"]["name"] == "Lung Neoplasms"
	# C08 and C08.381 are not in the shared tree.
	assert body["ancestors"] == []
	assert [(node["tree_number"], node["name"], node["papers"]) for node in body["children"]] == [
		("C08.381.540.140", "Small Cell Lung Carcinoma", 1),
		("C08.381.540.200", "Adenocarcinoma of Lung", 1),
	]
	# Small Cell sits in two places.
	assert body["children"][0]["tree_numbers"] == ["C04.588.894.797.520.109", "C08.381.540.140"]


def test_ancestors_from_the_top_down(client):
	body = client.get(CHILDREN, params={"parent": "C04.588"}).json()

	assert [place["name"] for place in body["ancestors"]] == ["Neoplasms"]
	assert [node["name"] for node in body["children"]] == ["Breast Neoplasms"]
	assert body["children"][0]["child_count"] == 0


def test_a_branch_lists_whole_levels(client):
	body = client.get(BRANCH).json()

	assert (body["root"]["tree_number"], body["root"]["name"], body["root"]["child_count"]) == ("C04", "Neoplasms", 1)
	assert body["ancestors"] == []
	assert (body["levels"], body["total_levels"], body["total"]) == (2, 2, 2)
	assert [node["name"] for node in body["places"]] == ["Neoplasms by Site", "Breast Neoplasms"]
	# A place is the same here as among its parent's children.
	assert body["places"][0] == client.get(CHILDREN).json()["children"][0]


def test_a_branch_stops_at_the_limit_but_keeps_its_first_level(client):
	body = client.get(BRANCH, params={"limit": 1}).json()

	assert (body["levels"], body["total_levels"], body["total"], len(body["places"])) == (1, 2, 2, 1)

	body = client.get(BRANCH, params={"root": "C08.381.540", "limit": 1}).json()

	assert (body["levels"], len(body["places"])) == (1, 2)


def test_a_branch_with_nothing_under_it(client):
	body = client.get(BRANCH, params={"root": "C08.381.540.200"}).json()

	assert body["root"]["name"] == "Adenocarcinoma of Lung"
	assert (body["levels"], body["total"], body["places"]) == (0, 0, [])


def test_every_place_a_term_sits(client):
	body = client.get(LOCATIONS, params={"term": "D008175"}).json()

	assert (body["ui"], body["name"]) == ("D008175", "Lung Neoplasms")
	assert [location["tree_number"] for location in body["locations"]] == ["C04.588.894.797.520", "C08.381.540"]
	assert [place["name"] for place in body["locations"][0]["ancestors"]] == ["Neoplasms", "Neoplasms by Site"]
	assert body["locations"][1]["ancestors"] == []


@pytest.mark.parametrize(
	("path", "params", "status"),
	[
		(CHILDREN, {"parent": "C04.999"}, 404),
		(CHILDREN, {"parent": "C4"}, 422),
		(CHILDREN, {"parent": "C04.588'; --"}, 422),
		(BRANCH, {"root": "C04.999"}, 404),
		(BRANCH, {"root": "C4"}, 422),
		(BRANCH, {"limit": 0}, 422),
		(LOCATIONS, {"term": "D999999"}, 404),
		(LOCATIONS, {"term": "lung"}, 422),
		(LOCATIONS, {}, 422),
	],
)
def test_bad_requests(client, path, params, status):
	assert client.get(path, params=params).status_code == status
