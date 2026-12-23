"""A term's trials as a list, and one trial, on small stores.

Trials (NCT ID: start, condition):

	1: 2020-06 (month only), Lung, Phase 3, with everything filled in
	2: 2022-03-05, Small Cell Lung, with almost nothing filled in
	3: 2021-01-01, observational, Lung
	4: 2021-01-01, Breast

Trial 1 has papers 1 (results), 4 and 999 (name the trial), and 3
(background), and grants R01CA000001, which the RePORTER store has,
U10CA999999, which it does not, and one from another funder.
"""

import datetime

import duckdb
import pytest

from .conftest import make_pubmed, settings_for
from .test_projects import make_reporter


TERM_TRIALS = "/api/v1/clinicaltrials/term-trials"
TRIAL = "/api/v1/clinicaltrials/trials/"

LUNG = "D008175"

COLUMNS = (
	"nct_id VARCHAR, nct_id_aliases VARCHAR[], brief_title VARCHAR, official_title VARCHAR, acronym VARCHAR, study_type VARCHAR, "
	"phases VARCHAR[], status VARCHAR, why_stopped VARCHAR, start_date DATE, start_date_month_only BOOLEAN, start_date_type VARCHAR, "
	"primary_completion_date DATE, primary_completion_date_month_only BOOLEAN, primary_completion_date_type VARCHAR, "
	"completion_date DATE, completion_date_month_only BOOLEAN, completion_date_type VARCHAR, last_updated DATE, "
	"enrollment BIGINT, enrollment_type VARCHAR, lead_sponsor VARCHAR, lead_sponsor_class VARCHAR, "
	'collaborators STRUCT("name" VARCHAR, "class" VARCHAR)[], primary_purpose VARCHAR, conditions VARCHAR[], countries VARCHAR[], '
	"sites INTEGER, has_results BOOLEAN"
)

FULL = {
	"nct_id": "NCT00000001",
	"nct_id_aliases": ["NCT00000099"],
	"brief_title": "Drug A in Lung Cancer",
	"official_title": "A Randomized Trial of Drug A",
	"acronym": "LUNG-A",
	"study_type": "INTERVENTIONAL",
	"phases": ["PHASE3"],
	"status": "ACTIVE_NOT_RECRUITING",
	"start_date": datetime.date(2020, 6, 1),
	"start_date_month_only": True,
	"start_date_type": "ACTUAL",
	"completion_date": datetime.date(2027, 1, 31),
	"completion_date_month_only": False,
	"completion_date_type": "ESTIMATED",
	"enrollment": 500,
	"enrollment_type": "ACTUAL",
	"lead_sponsor": "Univ A",
	"collaborators": [{"name": "National Cancer Institute (NCI)", "class": "NIH"}],
	"primary_purpose": "TREATMENT",
	"conditions": ["Lung Cancer"],
	"countries": ["Canada", "United States"],
	"sites": 12,
	"has_results": True,
}

TRIALS = [
	(FULL, LUNG),
	({"nct_id": "NCT00000002", "study_type": "INTERVENTIONAL", "start_date": datetime.date(2022, 3, 5)}, "D055752"),
	({"nct_id": "NCT00000003", "study_type": "OBSERVATIONAL", "start_date": datetime.date(2021, 1, 1)}, LUNG),
	({"nct_id": "NCT00000004", "study_type": "INTERVENTIONAL", "start_date": datetime.date(2021, 1, 1)}, "D001943"),
]


def make_trials(path):
	with duckdb.connect(str(path)) as connection:
		connection.execute(f"CREATE TABLE trials ({COLUMNS})")
		connection.execute("CREATE TABLE trial_mesh (nct_id VARCHAR, ui VARCHAR, name VARCHAR, kind VARCHAR)")
		connection.execute("CREATE TABLE trial_interventions (nct_id VARCHAR, position INTEGER, type VARCHAR, name VARCHAR)")
		connection.execute("CREATE TABLE trial_publications (nct_id VARCHAR, pmid BIGINT, type VARCHAR)")
		connection.execute("CREATE TABLE trial_grants (nct_id VARCHAR, grant_id VARCHAR, type VARCHAR, core_project_num VARCHAR)")

		for values, condition in TRIALS:
			values = {**values, "last_updated": datetime.date(2026, 12, 22)}
			connection.execute(
				f"INSERT INTO trials ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})", list(values.values())
			)
			connection.execute("INSERT INTO trial_mesh VALUES (?, ?, 'T', 'condition')", [values["nct_id"], condition])

		connection.execute(
			"INSERT INTO trial_interventions VALUES ('NCT00000001', 2, 'DIETARY_SUPPLEMENT', 'Vitamin'), ('NCT00000001', 1, 'DRUG', 'Drug A')"
		)
		connection.execute(
			"INSERT INTO trial_publications VALUES ('NCT00000001', 1, 'RESULT'), ('NCT00000001', 4, 'DERIVED'), "
			"('NCT00000001', 999, 'DERIVED'), ('NCT00000001', 3, 'BACKGROUND')"
		)
		connection.execute(
			"INSERT INTO trial_grants VALUES ('NCT00000001', 'Foundation-7', 'OTHER_GRANT', NULL), "
			"('NCT00000001', 'U10CA999999', 'NIH', 'U10CA999999'), ('NCT00000001', 'R01CA000001', 'NIH', 'R01CA000001')"
		)

	return path


@pytest.fixture
def trials(tmp_path):
	return make_trials(tmp_path / "clinicaltrials.duckdb")


@pytest.fixture
def client(trials, stores, tmp_path, client_for):
	return client_for(
		settings_for(
			mesh=stores["mesh"],
			clinicaltrials=trials,
			pubmed=make_pubmed(tmp_path / "trial_pubmed.duckdb"),
			reporter=make_reporter(tmp_path / "reporter.duckdb"),
		)
	)


def ids(client, **params):
	body = client.get(TERM_TRIALS, params={"term": LUNG, **params}).json()
	return body["total"], [item["nct_id"] for item in body["trials"]]


def test_lists_a_terms_trials_latest_first(client):
	body = client.get(TERM_TRIALS, params={"term": LUNG}).json()

	assert body["term"] == {"ui": LUNG, "name": "Lung Neoplasms"}
	assert (body["total"], body["offset"]) == (2, 0)
	assert body["trials"] == [
		{
			"nct_id": "NCT00000002", "title": None, "phase": "No Phase", "status": None,
			"start": {"date": "2022-03-05", "estimated": False}, "sponsor": None,
			"enrollment": None, "enrollment_estimated": False, "has_results": False,
		},
		{
			"nct_id": "NCT00000001", "title": "Drug A in Lung Cancer", "phase": "Phase 3", "status": "Active, Not Recruiting",
			"start": {"date": "2020-06", "estimated": False}, "sponsor": "Univ A",
			"enrollment": 500, "enrollment_estimated": False, "has_results": True,
		},
	]


def test_the_list_follows_the_filters_and_pages(client):
	assert ids(client, include_narrower=False) == (1, ["NCT00000001"])
	assert ids(client, start_year=2021) == (1, ["NCT00000002"])
	assert ids(client, limit=1, offset=1) == (2, ["NCT00000001"])


def test_the_list_can_be_filtered_by_phase_and_status(client):
	assert ids(client, phase="phase-3") == (1, ["NCT00000001"])
	assert ids(client, phase="none") == (1, ["NCT00000002"])
	assert ids(client, status="active") == (1, ["NCT00000001"])
	assert ids(client, status="unknown") == (1, ["NCT00000002"])
	assert ids(client, phase="phase-3", status="active") == (1, ["NCT00000001"])
	assert ids(client, phase="phase-3", status="unknown") == (0, [])

	body = client.get(TERM_TRIALS, params={"term": LUNG, "phase": "phase-3", "status": "active"}).json()

	assert (body["phase"], body["status"]) == ("phase-3", "active")


@pytest.mark.parametrize("by", ["phase", "status"])
def test_a_filtered_total_is_the_groups_total(client, by):
	groups = client.get(TERM_TRIALS + "-by", params={"term": LUNG, "by": by}).json()["groups"]

	assert {group["id"]: ids(client, **{by: group["id"]})[0] for group in groups} == {
		group["id"]: group["total"] for group in groups
	}


def test_one_trial(client):
	body = client.get(TRIAL + "NCT00000001").json()

	assert (body["title"], body["official_title"], body["acronym"]) == (
		"Drug A in Lung Cancer", "A Randomized Trial of Drug A", "LUNG-A",
	)
	assert (body["study_type"], body["phase"], body["purpose"], body["status"]) == (
		"Interventional", "Phase 3", "Treatment", "Active, Not Recruiting",
	)
	assert body["start"] == {"date": "2020-06", "estimated": False}
	assert body["primary_completion"] is None
	assert body["completion"] == {"date": "2027-01-31", "estimated": True}
	assert body["collaborators"] == ["National Cancer Institute (NCI)"]
	assert (body["countries"], body["sites"], body["has_results"]) == (["Canada", "United States"], 12, True)
	assert body["treatments"] == [{"type": "Drug", "name": "Drug A"}, {"type": "Dietary Supplement", "name": "Vitamin"}]


def test_a_trials_papers_leave_out_background(client):
	body = client.get(TRIAL + "NCT00000001").json()

	assert body["papers_total"] == 3
	assert [(paper["pmid"], paper["year"], paper["reports_results"]) for paper in body["papers"]] == [
		(999, None, False), (4, 2022, False), (1, 2019, True),
	]

	page = client.get(TRIAL + "NCT00000001", params={"limit": 1, "offset": 1}).json()

	assert (page["papers_total"], page["offset"], [paper["pmid"] for paper in page["papers"]]) == (3, 1, [4])


def test_a_trials_grants(client):
	assert client.get(TRIAL + "NCT00000001").json()["grants"] == [
		{"grant_id": "R01CA000001", "agency": "NIH", "core_project_num": "R01CA000001", "in_reporter": True, "title": "Lung title"},
		{"grant_id": "U10CA999999", "agency": "NIH", "core_project_num": "U10CA999999", "in_reporter": False, "title": None},
		{"grant_id": "Foundation-7", "agency": None, "core_project_num": None, "in_reporter": False, "title": None},
	]


def test_a_trial_without_the_other_stores(trials, client_for):
	body = client_for(settings_for(clinicaltrials=trials)).get(TRIAL + "NCT00000001").json()

	assert [(paper["pmid"], paper["year"]) for paper in body["papers"]] == [(999, None), (4, None), (1, None)]
	assert not any(grant["in_reporter"] for grant in body["grants"])


def test_other_ids_and_other_kinds_of_study(client):
	assert client.get(TRIAL + "nct00000099").json()["nct_id"] == "NCT00000001"

	study = client.get(TRIAL + "NCT00000003").json()

	assert (study["study_type"], study["phase"], study["papers"], study["conditions"]) == ("Observational", None, [], [])


@pytest.mark.parametrize(
	("path", "params", "status"),
	[
		(TERM_TRIALS, {}, 422),
		(TERM_TRIALS, {"term": "lung"}, 422),
		(TERM_TRIALS, {"term": LUNG, "limit": 101}, 422),
		(TERM_TRIALS, {"term": LUNG, "start_year": 2022, "end_year": 2020}, 422),
		(TERM_TRIALS, {"term": LUNG, "phase": "phase-9"}, 422),
		(TERM_TRIALS, {"term": LUNG, "status": "RECRUITING"}, 422),
		(TERM_TRIALS, {"term": "D999999"}, 404),
		(TRIAL + "lung", {}, 422),
		(TRIAL + "NCT00000001", {"offset": -1}, 422),
		(TRIAL + "NCT99999999", {}, 404),
	],
)
def test_bad_requests(client, path, params, status):
	assert client.get(path, params=params).status_code == status


def test_needs_the_trials_store(stores, client_for):
	client = client_for(settings_for(**stores))

	assert client.get(TERM_TRIALS, params={"term": LUNG}).status_code == 503
	assert client.get(TRIAL + "NCT00000001").status_code == 503
