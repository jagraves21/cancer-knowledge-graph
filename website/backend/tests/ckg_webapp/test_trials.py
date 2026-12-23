"""Clinical trials per year, on a small ClinicalTrials.gov store.

Trials (NCT ID: start, conditions), with the MeSH tree of conftest. The
data is from 2026-12-22, and all are interventional unless they say so:

	1: 2019, Lung
	2: 2020, Small Cell Lung and Lung
	3: 2020, Adenocarcinoma of Lung (only under C08)
	4: 2022, Breast
	5: no start date, Lung
	6: 2027, not started yet, Lung
	7: 2020, observational, Lung
	8: 2020, Lung, the organ, with Lung Neoplasms among its treatments' terms
	9: 2020, no MeSH terms

DETAILS has the phases, status, and sponsor class of some of them; the
others have none.
"""

import duckdb
import pytest

from .conftest import settings_for


TRIALS_PER_YEAR = "/api/v1/clinicaltrials/trials-per-year"
TERM_TRIALS_BY = "/api/v1/clinicaltrials/term-trials-by"

LUNG = "D008175"
BREAST = "D001943"

TRIALS = [
	("NCT00000001", "INTERVENTIONAL", "2019-03-01", [(LUNG, "condition")]),
	("NCT00000002", "INTERVENTIONAL", "2020-01-15", [("D055752", "condition"), (LUNG, "condition")]),
	("NCT00000003", "INTERVENTIONAL", "2020-06-01", [("D000077192", "condition")]),
	("NCT00000004", "INTERVENTIONAL", "2022-02-01", [(BREAST, "condition")]),
	("NCT00000005", "INTERVENTIONAL", None, [(LUNG, "condition")]),
	("NCT00000006", "INTERVENTIONAL", "2027-01-01", [(LUNG, "condition")]),
	("NCT00000007", "OBSERVATIONAL", "2020-01-01", [(LUNG, "condition")]),
	("NCT00000008", "INTERVENTIONAL", "2020-01-01", [("D008168", "condition"), (LUNG, "intervention")]),
	("NCT00000009", "INTERVENTIONAL", "2020-01-01", []),
]

DETAILS = {
	"NCT00000001": (["PHASE2", "PHASE3"], "COMPLETED", "NIH"),
	"NCT00000002": (["PHASE3"], "ENROLLING_BY_INVITATION", "INDUSTRY"),
}


def make_trials(path, trials=TRIALS, details=DETAILS):
	with duckdb.connect(str(path)) as connection:
		connection.execute(
			"CREATE TABLE trials (nct_id VARCHAR, study_type VARCHAR, start_date DATE, last_updated DATE, "
			"phases VARCHAR[], status VARCHAR, lead_sponsor_class VARCHAR)"
		)
		connection.execute("CREATE TABLE trial_mesh (nct_id VARCHAR, ui VARCHAR, name VARCHAR, kind VARCHAR)")

		for nct_id, study_type, start, terms in trials:
			connection.execute(
				"INSERT INTO trials VALUES (?, ?, ?, '2026-12-22', ?, ?, ?)",
				[nct_id, study_type, start, *details.get(nct_id, (None, None, None))],
			)

			for ui, kind in terms:
				connection.execute("INSERT INTO trial_mesh VALUES (?, ?, 'T', ?)", [nct_id, ui, kind])

	return path


@pytest.fixture
def client(stores, client_for, tmp_path):
	return client_for(settings_for(mesh=stores["mesh"], clinicaltrials=make_trials(tmp_path / "clinicaltrials.duckdb")))


def years(counts):
	return {item["year"]: item["trials"] for item in counts}


def test_trials_per_year(client):
	body = client.get(TRIALS_PER_YEAR, params={"term": [LUNG, BREAST]}).json()

	assert (body["start_year"], body["end_year"], body["provisional_from"]) == (2019, 2022, 2025)
	assert [(item["ui"], item["name"], item["total"]) for item in body["series"]] == [
		(LUNG, "Lung Neoplasms", 3),
		(BREAST, "Breast Neoplasms", 1),
	]
	assert years(body["series"][0]["counts"]) == {2019: 1, 2020: 2, 2021: 0, 2022: 0}
	assert years(body["series"][1]["counts"]) == {2019: 0, 2020: 0, 2021: 0, 2022: 1}
	assert years(body["cancer_trials"]) == {2019: 1, 2020: 2, 2021: 0, 2022: 1}


def test_without_narrower_terms(client):
	body = client.get(TRIALS_PER_YEAR, params={"term": LUNG, "include_narrower": False}).json()

	assert years(body["series"][0]["counts"]) == {2019: 1, 2020: 1}


def test_a_term_never_outnumbers_cancer_trials(client):
	# Adenocarcinoma of Lung sits only under C08 here, and still counts as cancer.
	body = client.get(TRIALS_PER_YEAR, params={"term": "D000077192"}).json()

	assert years(body["series"][0]["counts"]) == {2020: 1}
	assert years(body["cancer_trials"]) == {2020: 2}


def test_year_range(client):
	body = client.get(TRIALS_PER_YEAR, params={"term": LUNG, "start_year": 2020, "end_year": 2021}).json()

	assert body["series"][0]["total"] == 2
	assert years(body["series"][0]["counts"]) == {2020: 2, 2021: 0}
	assert years(body["cancer_trials"]) == {2020: 2, 2021: 0}


def test_a_store_with_no_trials(stores, client_for, tmp_path):
	path = make_trials(tmp_path / "empty.duckdb", trials=[])
	body = client_for(settings_for(mesh=stores["mesh"], clinicaltrials=path)).get(TRIALS_PER_YEAR, params={"term": LUNG}).json()

	assert (body["start_year"], body["end_year"], body["provisional_from"]) == (None, None, None)
	assert body["series"][0]["total"] == 0 and body["cancer_trials"] == []


@pytest.mark.parametrize(
	("params", "status"),
	[
		({}, 422),
		({"term": "lung"}, 422),
		({"term": [f"D{number:06}" for number in range(11)]}, 422),
		({"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999"}, 404),
	],
)
def test_bad_requests(client, params, status):
	assert client.get(TRIALS_PER_YEAR, params=params).status_code == status


def test_needs_the_trials_store(stores, client_for):
	response = client_for(settings_for(**stores)).get(TRIALS_PER_YEAR, params={"term": LUNG})

	assert response.status_code == 503
	assert "clinicaltrials" in response.json()["detail"]


def split(client, by, **params):
	body = client.get(TERM_TRIALS_BY, params={"term": LUNG, "by": by, **params}).json()
	return body, {group["id"]: years(group["counts"]) for group in body["groups"] if group["total"]}


def test_term_trials_by_phase(client):
	body, groups = split(client, "phase")

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["start_year"], body["end_year"], body["provisional_from"], body["total"]) == (2019, 2020, 2025, 3)
	assert years(body["counts"]) == {2019: 1, 2020: 2}
	assert groups == {"phase-2-3": {2019: 1, 2020: 0}, "phase-3": {2019: 0, 2020: 1}, "none": {2019: 0, 2020: 1}}
	assert len(body["groups"]) == 8


def test_term_trials_by_status_and_sponsor(client):
	assert split(client, "status")[1] == {
		"completed": {2019: 1, 2020: 0},
		"recruiting": {2019: 0, 2020: 1},
		"unknown": {2019: 0, 2020: 1},
	}
	assert split(client, "sponsor")[1] == {
		"industry": {2019: 0, 2020: 1},
		"nih": {2019: 1, 2020: 0},
		"unknown": {2019: 0, 2020: 1},
	}


@pytest.mark.parametrize(
	("phases", "group"),
	[
		(["EARLY_PHASE1"], "early-phase-1"),
		(["PHASE1"], "phase-1"),
		(["PHASE1", "PHASE2"], "phase-1-2"),
		(["PHASE2"], "phase-2"),
		(["PHASE4"], "phase-4"),
		(["NA"], "none"),
		([], "none"),
	],
)
def test_phase_groups(stores, client_for, tmp_path, phases, group):
	path = make_trials(tmp_path / "phases.duckdb", trials=TRIALS[:1], details={"NCT00000001": (phases, "COMPLETED", "NIH")})
	client = client_for(settings_for(mesh=stores["mesh"], clinicaltrials=path))

	assert list(split(client, "phase")[1]) == [group]


def test_term_trials_by_follows_the_filters(client):
	assert years(split(client, "phase", include_narrower=False)[0]["counts"]) == {2019: 1, 2020: 1}
	assert years(split(client, "phase", start_year=2020, end_year=2021)[0]["counts"]) == {2020: 2, 2021: 0}


def test_term_trials_by_for_a_term_without_trials(stores, client_for, tmp_path):
	client = client_for(settings_for(mesh=stores["mesh"], clinicaltrials=make_trials(tmp_path / "empty.duckdb", trials=[])))
	body, groups = split(client, "phase")

	assert (body["start_year"], body["total"], body["counts"], groups) == (None, 0, [], {})


@pytest.mark.parametrize(
	("params", "status"),
	[
		({"by": "phase"}, 422),
		({"term": LUNG}, 422),
		({"term": LUNG, "by": "country"}, 422),
		({"term": "lung", "by": "phase"}, 422),
		({"term": LUNG, "by": "phase", "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999", "by": "phase"}, 404),
	],
)
def test_term_trials_by_bad_requests(client, params, status):
	assert client.get(TERM_TRIALS_BY, params=params).status_code == status


def test_term_trials_by_needs_the_trials_store(stores, client_for):
	assert client_for(settings_for(**stores)).get(TERM_TRIALS_BY, params={"term": LUNG, "by": "phase"}).status_code == 503
