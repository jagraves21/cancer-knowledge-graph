"""One NIH project's trials, on the small stores of test_trial_records.

R01CA000001 is on trial 1 in both sources (RePORTER has it under its older
ID), on trials 2 (interventional) and 3 (observational) in RePORTER only,
on trial 4 on ClinicalTrials.gov only, and on a study that the
ClinicalTrials.gov store does not have.
"""

import duckdb
import pytest

from .conftest import settings_for
from .test_projects import make_reporter
from .test_trial_records import make_trials


PROJECT = "/api/v1/reporter/projects/"

STUDIES = [
	("R01CA000001", "NCT00000099", "Drug A", "ACTIVE, NOT RECRUITING"),
	("R01CA000001", "NCT00000002", "Second", "COMPLETED"),
	("R01CA000001", "NCT00000003", "Watched", "COMPLETED"),
	("R01CA000001", "NCT77777777", "Not in the store", "NOT YET RECRUITING"),
	("R21CA000009", "NCT00000004", "Another project's", "COMPLETED"),
]


@pytest.fixture
def paths(tmp_path):
	reporter = make_reporter(tmp_path / "reporter.duckdb")
	trials = make_trials(tmp_path / "clinicaltrials.duckdb")

	with duckdb.connect(str(reporter)) as connection:
		connection.execute(
			"CREATE TABLE clinical_studies (core_project_num VARCHAR, nct_id VARCHAR, study_title VARCHAR, study_status VARCHAR)"
		)
		connection.executemany("INSERT INTO clinical_studies VALUES (?, ?, ?, ?)", STUDIES)

	with duckdb.connect(str(trials)) as connection:
		connection.execute("INSERT INTO trial_grants VALUES ('NCT00000004', '5R01CA000001-03', 'NIH', 'R01CA000001')")

	return {"reporter": reporter, "clinicaltrials": trials}


@pytest.fixture
def client(paths, client_for):
	return client_for(settings_for(**paths))


def test_lists_trials_from_both_sources_once_each(client):
	body = client.get(PROJECT + "r01ca000001/trials").json()

	assert (body["core_project_num"], body["total"], body["other_studies"], body["offset"]) == ("R01CA000001", 4, 1, 0)
	assert [(item["nct_id"], item["listed_by_sponsor"], item["listed_by_reporter"]) for item in body["trials"]] == [
		("NCT00000002", False, True),
		("NCT00000004", True, False),
		("NCT00000001", True, True),
		("NCT77777777", False, True),
	]
	assert body["trials"][2] == {
		"nct_id": "NCT00000001", "title": "Drug A in Lung Cancer", "phase": "Phase 3", "status": "Active, Not Recruiting",
		"start": {"date": "2020-06", "estimated": False}, "in_clinicaltrials": True,
		"listed_by_sponsor": True, "listed_by_reporter": True,
	}
	assert body["trials"][3] == {
		"nct_id": "NCT77777777", "title": "Not in the store", "phase": None, "status": "Not Yet Recruiting",
		"start": None, "in_clinicaltrials": False, "listed_by_sponsor": False, "listed_by_reporter": True,
	}


def test_pages_of_trials(client):
	body = client.get(PROJECT + "R01CA000001/trials", params={"limit": 2, "offset": 1}).json()

	assert (body["total"], body["offset"]) == (4, 1)
	assert [item["nct_id"] for item in body["trials"]] == ["NCT00000004", "NCT00000001"]


def test_without_the_trials_store_reporter_answers_alone(paths, client_for):
	body = client_for(settings_for(reporter=paths["reporter"])).get(PROJECT + "R01CA000001/trials").json()

	assert (body["total"], body["other_studies"]) == (4, 0)
	assert (body["trials"][-1]["title"], body["trials"][-1]["status"]) == ("Second", "Completed")
	assert {item["status"] for item in body["trials"]} == {"Active, Not Recruiting", "Completed", "Not Yet Recruiting"}
	assert not any(item["in_clinicaltrials"] or item["listed_by_sponsor"] or item["phase"] or item["start"] for item in body["trials"])


def test_a_project_with_no_trials(client):
	body = client.get(PROJECT + "R01CA999999/trials").json()

	assert (body["total"], body["other_studies"], body["trials"]) == (0, 0, [])


def test_bad_requests(paths, client, client_for):
	assert client.get(PROJECT + "R01-CA/trials").status_code == 422
	assert client.get(PROJECT + "R01CA000001/trials", params={"limit": 0}).status_code == 422
	assert client_for(settings_for(clinicaltrials=paths["clinicaltrials"])).get(PROJECT + "R01CA000001/trials").status_code == 503
