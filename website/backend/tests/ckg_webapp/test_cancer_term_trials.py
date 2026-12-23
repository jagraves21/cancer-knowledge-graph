"""Every cancer term's papers and trials, on the stores of conftest and test_trials.

Over 2019 to 2022, Lung has papers 1, 2, and 3 and trials 1, 2, and 3, and
Breast paper 4 and trial 4. Papers 6 and 7 and trials 8 and 9 are on no
cancer term. Paper 3 and trial 3 are on Adenocarcinoma of Lung, which is
under Lung but, sitting only in C08, not under Neoplasms by Site. Undated, future, and
observational trials do not count.
"""

import pytest

from .conftest import settings_for
from .test_trials import make_trials


ROUTE = "/api/v1/clinicaltrials/cancer-term-trials"

YEARS = {"start_year": 2019, "end_year": 2022}


@pytest.fixture
def trials(tmp_path):
	return make_trials(tmp_path / "clinicaltrials.duckdb")


@pytest.fixture
def client(stores, client_for, trials):
	return client_for(settings_for(mesh=stores["mesh"], pubmed=stores["pubmed"], clinicaltrials=trials))


def counts(body):
	return {term["name"]: (term["papers"], term["trials"]) for term in body["terms"]}


def test_counts_every_cancer_term(client):
	body = client.get(ROUTE, params={**YEARS, "min_papers": 1}).json()

	assert (body["start_year"], body["end_year"], body["min_papers"], body["provisional_from"]) == (2019, 2022, 1, 2025)
	assert (body["papers"], body["trials"], body["excluded"]) == (4, 4, 0)
	assert counts(body) == {
		"Neoplasms by Site": (3, 3),
		"Lung Neoplasms": (3, 3),
		"Breast Neoplasms": (1, 1),
		"Small Cell Lung Carcinoma": (1, 1),
	}
	assert body["terms"][0] == {
		"ui": "D008175", "name": "Lung Neoplasms", "tree_numbers": ["C04.588.894.797.520"], "papers": 3, "trials": 3,
	}


def test_the_counts_match_the_terms_own(client):
	listed = client.get(ROUTE, params={**YEARS, "min_papers": 1}).json()["terms"]
	params = {"term": [term["ui"] for term in listed], **YEARS}
	series = client.get("/api/v1/clinicaltrials/trials-per-year", params=params).json()["series"]

	assert {item["ui"]: item["total"] for item in series} == {term["ui"]: term["trials"] for term in listed}


def test_years_and_fewest_papers(client):
	assert counts(client.get(ROUTE, params={"start_year": 2019, "end_year": 2019, "min_papers": 1}).json()) == {
		"Neoplasms by Site": (1, 1), "Lung Neoplasms": (1, 1),
	}

	body = client.get(ROUTE, params={**YEARS, "min_papers": 2}).json()

	assert (list(counts(body)), body["excluded"]) == (["Lung Neoplasms", "Neoplasms by Site"], 2)


def test_a_term_with_papers_and_no_trials_is_listed(stores, client_for, tmp_path):
	client = client_for(
		settings_for(mesh=stores["mesh"], pubmed=stores["pubmed"], clinicaltrials=make_trials(tmp_path / "few.duckdb", trials=[]))
	)

	assert counts(client.get(ROUTE, params={**YEARS, "min_papers": 3}).json()) == {
		"Neoplasms by Site": (3, 0), "Lung Neoplasms": (3, 0),
	}


def test_default_years_are_the_recent_period(client):
	growth = client.get("/api/v1/pubmed/term-growth", params={"earlier": "2019-2019", "min_papers": 1}).json()
	body = client.get(ROUTE).json()

	assert (body["start_year"], body["end_year"]) == (growth["recent"]["start_year"], growth["recent"]["end_year"])


def test_bad_requests(client, stores, client_for, trials):
	assert client.get(ROUTE, params={"start_year": 2020}).status_code == 422
	assert client.get(ROUTE, params={"start_year": 2020, "end_year": 2010}).status_code == 422
	assert client.get(ROUTE, params={"min_papers": 0}).status_code == 422
	assert client_for(settings_for(mesh=stores["mesh"], clinicaltrials=trials)).get(ROUTE).status_code == 503
	assert client_for(settings_for(mesh=stores["mesh"], pubmed=stores["pubmed"])).get(ROUTE).status_code == 503
