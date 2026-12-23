from datetime import date

from ckg_clinicaltrials.builder import TABLES, trial_rows

from .full_trial import full_trial, withheld_trial


def test_a_full_trial():
	rows = trial_rows(full_trial())

	assert rows["trials"] == [{
		"nct_id": "NCT00000135",
		"nct_id_aliases": ["NCT00000999"],
		"org_study_id": "ABC-1",
		"brief_title": "Drug A for Lung Cancer",
		"official_title": "A Phase 1/2 Study of Drug A",
		"acronym": "ALC",
		"study_type": "INTERVENTIONAL",
		"phases": ["PHASE1", "PHASE2"],
		"status": "TERMINATED",
		"why_stopped": "Slow enrollment",
		"start_date": date(2019, 5, 1),
		"start_date_month_only": True,
		"start_date_type": None,
		"primary_completion_date": date(2021, 6, 30),
		"primary_completion_date_month_only": False,
		"primary_completion_date_type": "ACTUAL",
		"completion_date": date(2027, 1, 1),
		"completion_date_month_only": True,
		"completion_date_type": "ESTIMATED",
		"first_submitted": date(2019, 4, 1),
		"first_posted": date(2019, 4, 3),
		"results_first_posted": date(2022, 2, 1),
		"last_updated": date(2023, 3, 4),
		"enrollment": 42,
		"enrollment_type": "ACTUAL",
		"lead_sponsor": "A University",
		"lead_sponsor_class": "OTHER",
		"collaborators": [{"name": "National Cancer Institute (NCI)", "class": "NIH"}],
		"primary_purpose": "TREATMENT",
		"allocation": "RANDOMIZED",
		"intervention_model": "PARALLEL",
		"masking": "DOUBLE",
		"observational_model": None,
		"time_perspective": None,
		"sex": "ALL",
		"minimum_age": "18 Years",
		"maximum_age": None,
		"conditions": ["Lung Cancer", "NSCLC"],
		"countries": ["Canada", "United States"],
		"sites": 4,
		"has_results": True,
	}]
	# The broader term, Neoplasms, is not the trial's own.
	assert [(row["kind"], row["ui"], row["name"]) for row in rows["trial_mesh"]] == [
		("condition", "D008175", "Lung Neoplasms"),
		("intervention", "C416835", "drug A"),
	]
	assert [(row["position"], row["type"], row["name"], row["other_names"]) for row in rows["trial_interventions"]] == [
		(1, "DRUG", "Drug A 10 mg", ["A-1"]),
		(2, "PROCEDURE", None, []),
	]
	assert [(row["pmid"], row["type"]) for row in rows["trial_publications"]] == [(111, "DERIVED"), (222, "BACKGROUND")]
	assert [(row["grant_id"], row["type"], row["core_project_num"]) for row in rows["trial_grants"]] == [
		("5R01CA123456-07A1", "NIH", "R01CA123456"),
		("N01CM62208", "NIH", "N01CM62208"),
		("577", "NIH", None),
		("R01XX999999", "OTHER_GRANT", None),
	]


def test_a_trial_with_almost_nothing():
	rows = trial_rows(withheld_trial())
	trial = rows["trials"][0]

	assert trial["status"] == "WITHHELD"
	assert trial["study_type"] is trial["enrollment"] is trial["sites"] is trial["lead_sponsor"] is None
	assert trial["phases"] == trial["conditions"] == trial["countries"] == []
	assert trial["has_results"] is False
	assert not any(rows[table] for table in TABLES if table != "trials")


def test_rows_have_the_tables_columns():
	for table, rows in trial_rows(full_trial()).items():
		assert all(row.keys() == TABLES[table].keys() for row in rows)


def test_repeated_terms_and_papers_count_once():
	trial = full_trial()
	trial["derivedSection"]["conditionBrowseModule"]["meshes"] *= 2
	trial["protocolSection"]["referencesModule"]["references"] *= 2
	rows = trial_rows(trial)

	assert len(rows["trial_mesh"]) == 2
	assert len(rows["trial_publications"]) == 2
