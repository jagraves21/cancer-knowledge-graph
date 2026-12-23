"""Which of a term's finished trials reported results, on the mesh store of conftest.

Trials (NCT ID: started, finished, status, results posted, papers), all
interventional and on Lung Neoplasms but the last:

	1: 2015, 2018, completed, posted, a paper that reports it
	2: 2015, 2018, completed, posted, only background papers
	3: 2016, 2020, terminated, not posted, two papers that name it
	4: 2016, 2020, completed, not posted, no papers (Small Cell Lung)
	5: 2016, no date, completed, posted
	6: 2016, 2020, withdrawn
	7: 2016, 2020, active
	8: 2016, 2020, completed, posted (Breast)
"""

import duckdb
import pytest

from .conftest import settings_for
from .test_trials import make_trials


TERM_RESULTS = "/api/v1/clinicaltrials/term-results"

LUNG = "D008175"

TRIALS = [
	("NCT00000001", LUNG, 2015, "COMPLETED", 2018, True, ["RESULT"]),
	("NCT00000002", LUNG, 2015, "COMPLETED", 2018, True, ["BACKGROUND"]),
	("NCT00000003", LUNG, 2016, "TERMINATED", 2020, False, ["DERIVED", "DERIVED"]),
	("NCT00000004", "D055752", 2016, "COMPLETED", 2020, False, []),
	("NCT00000005", LUNG, 2016, "COMPLETED", None, True, []),
	("NCT00000006", LUNG, 2016, "WITHDRAWN", 2020, False, []),
	("NCT00000007", LUNG, 2016, "ACTIVE_NOT_RECRUITING", 2020, False, []),
	("NCT00000008", "D001943", 2016, "COMPLETED", 2020, True, []),
]


@pytest.fixture
def client(stores, client_for, tmp_path):
	path = make_trials(
		tmp_path / "clinicaltrials.duckdb",
		trials=[(nct_id, "INTERVENTIONAL", f"{started}-01-01", [(ui, "condition")]) for nct_id, ui, started, *_ in TRIALS],
		details={nct_id: (None, status, None) for nct_id, _, _, status, *_ in TRIALS},
	)

	with duckdb.connect(str(path)) as connection:
		connection.execute("ALTER TABLE trials ADD COLUMN primary_completion_date DATE")
		connection.execute("ALTER TABLE trials ADD COLUMN has_results BOOLEAN")
		connection.execute("CREATE TABLE trial_publications (nct_id VARCHAR, pmid BIGINT, type VARCHAR)")

		for nct_id, _, _, _, finished, posted, papers in TRIALS:
			connection.execute(
				"UPDATE trials SET primary_completion_date = ?, has_results = ? WHERE nct_id = ?",
				[f"{finished}-06-01" if finished else None, posted, nct_id],
			)

			for pmid, kind in enumerate(papers, start=1):
				connection.execute("INSERT INTO trial_publications VALUES (?, ?, ?)", [nct_id, pmid, kind])

	return client_for(settings_for(mesh=stores["mesh"], clinicaltrials=path))


def groups(body):
	return {
		group["id"]: {item["year"]: item["trials"] for item in group["counts"] if item["trials"]}
		for group in body["groups"]
	}


def test_groups_add_up_to_the_finished_trials(client):
	body = client.get(TERM_RESULTS, params={"term": LUNG}).json()

	assert (body["start_year"], body["end_year"], body["provisional_from"], body["total"]) == (2018, 2020, 2025, 4)
	assert body["counts"] == [{"year": 2018, "trials": 2}, {"year": 2019, "trials": 0}, {"year": 2020, "trials": 2}]
	assert groups(body) == {"posted-and-paper": {2018: 1}, "posted": {2018: 1}, "paper": {2020: 1}, "none": {2020: 1}}


def test_years_are_when_a_trial_finished(client):
	body = client.get(TERM_RESULTS, params={"term": LUNG, "start_year": 2019, "end_year": 2020}).json()

	assert body["total"] == 2
	assert client.get(TERM_RESULTS, params={"term": LUNG, "start_year": 2015, "end_year": 2016}).json()["total"] == 0


def test_without_narrower_terms(client):
	body = client.get(TERM_RESULTS, params={"term": LUNG, "include_narrower": False}).json()

	assert body["total"] == 3
	assert groups(body)["none"] == {}


@pytest.mark.parametrize(
	("params", "status"),
	[
		({}, 422),
		({"term": "lung"}, 422),
		({"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		({"term": "D999999"}, 404),
	],
)
def test_errors(client, params, status):
	assert client.get(TERM_RESULTS, params=params).status_code == status
