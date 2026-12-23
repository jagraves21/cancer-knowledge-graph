"""Turn a trial into rows of the build's tables."""

from .. import helpers


TRIALS = "trials"
TRIAL_MESH = "trial_mesh"
TRIAL_INTERVENTIONS = "trial_interventions"
TRIAL_PUBLICATIONS = "trial_publications"
TRIAL_GRANTS = "trial_grants"

# Each table's columns, as DuckDB types. Its file is the name plus ".parquet".
TABLES = {
	TRIALS: {
		"nct_id": "VARCHAR",
		"nct_id_aliases": "VARCHAR[]",
		"org_study_id": "VARCHAR",
		"brief_title": "VARCHAR",
		"official_title": "VARCHAR",
		"acronym": "VARCHAR",
		"study_type": "VARCHAR",
		"phases": "VARCHAR[]",
		"status": "VARCHAR",
		"why_stopped": "VARCHAR",
		"start_date": "DATE",
		"start_date_month_only": "BOOLEAN",
		"start_date_type": "VARCHAR",
		"primary_completion_date": "DATE",
		"primary_completion_date_month_only": "BOOLEAN",
		"primary_completion_date_type": "VARCHAR",
		"completion_date": "DATE",
		"completion_date_month_only": "BOOLEAN",
		"completion_date_type": "VARCHAR",
		"first_submitted": "DATE",
		"first_posted": "DATE",
		"results_first_posted": "DATE",
		"last_updated": "DATE",
		"enrollment": "BIGINT",
		"enrollment_type": "VARCHAR",
		"lead_sponsor": "VARCHAR",
		"lead_sponsor_class": "VARCHAR",
		"collaborators": "STRUCT(name VARCHAR, class VARCHAR)[]",
		"primary_purpose": "VARCHAR",
		"allocation": "VARCHAR",
		"intervention_model": "VARCHAR",
		"masking": "VARCHAR",
		"observational_model": "VARCHAR",
		"time_perspective": "VARCHAR",
		"sex": "VARCHAR",
		"minimum_age": "VARCHAR",
		"maximum_age": "VARCHAR",
		"conditions": "VARCHAR[]",
		"countries": "VARCHAR[]",
		"sites": "INTEGER",
		"has_results": "BOOLEAN",
	},
	TRIAL_MESH: {
		"nct_id": "VARCHAR",
		"ui": "VARCHAR",
		"name": "VARCHAR",
		"kind": "VARCHAR",
	},
	TRIAL_INTERVENTIONS: {
		"nct_id": "VARCHAR",
		"position": "INTEGER",
		"type": "VARCHAR",
		"name": "VARCHAR",
		"other_names": "VARCHAR[]",
	},
	TRIAL_PUBLICATIONS: {
		"nct_id": "VARCHAR",
		"pmid": "BIGINT",
		"type": "VARCHAR",
	},
	TRIAL_GRANTS: {
		"nct_id": "VARCHAR",
		"grant_id": "VARCHAR",
		"type": "VARCHAR",
		"core_project_num": "VARCHAR",
	},
}

# How each table is sorted.
SORT = {
	TRIALS: "nct_id",
	TRIAL_MESH: "nct_id, kind, ui",
	TRIAL_INTERVENTIONS: "nct_id, position",
	TRIAL_PUBLICATIONS: "nct_id, pmid, type",
	TRIAL_GRANTS: "nct_id, type, grant_id",
}


def trial_rows(trial):
	"""Return ``{table name: [row, ...]}`` for one trial, with a ``dict`` per row."""
	nct_id = helpers.get_nct_id(trial)

	# Keyed by kind and UI, so a term listed twice counts once.
	mesh = {
		(kind, term.ui): term.name
		for kind, terms in (
			("condition", helpers.get_condition_mesh(trial)),
			("intervention", helpers.get_intervention_mesh(trial)),
		)
		for term in terms
	}
	papers = [(paper.pmid, paper.kind) for paper in helpers.get_publications(trial)]

	return {
		TRIALS: [_trial_row(trial)],
		TRIAL_MESH: [{"nct_id": nct_id, "ui": ui, "name": name, "kind": kind} for (kind, ui), name in mesh.items()],
		TRIAL_INTERVENTIONS: [
			{
				"nct_id": nct_id,
				"position": position,
				"type": item.kind,
				"name": item.name,
				"other_names": list(item.other_names),
			}
			for position, item in enumerate(helpers.get_interventions(trial), start=1)
		],
		# dict.fromkeys drops repeats and keeps the order.
		TRIAL_PUBLICATIONS: [{"nct_id": nct_id, "pmid": pmid, "type": kind} for pmid, kind in dict.fromkeys(papers)],
		TRIAL_GRANTS: [
			{
				"nct_id": nct_id,
				"grant_id": grant.grant_id,
				"type": grant.kind,
				"core_project_num": grant.core_project_num,
			}
			for grant in helpers.get_grants(trial)
		],
	}


def _trial_row(trial):
	design = helpers.get_design(trial)
	eligibility = helpers.get_eligibility(trial)
	enrollment = helpers.get_enrollment(trial)
	sponsor = helpers.get_lead_sponsor(trial)

	return {
		"nct_id": helpers.get_nct_id(trial),
		"nct_id_aliases": helpers.get_nct_id_aliases(trial),
		"org_study_id": helpers.get_org_study_id(trial),
		"brief_title": helpers.get_brief_title(trial),
		"official_title": helpers.get_official_title(trial),
		"acronym": helpers.get_acronym(trial),
		"study_type": helpers.get_study_type(trial),
		"phases": helpers.get_phases(trial),
		"status": helpers.get_status(trial),
		"why_stopped": helpers.get_why_stopped(trial),
		**_date_columns("start_date", helpers.get_start_date(trial)),
		**_date_columns("primary_completion_date", helpers.get_primary_completion_date(trial)),
		**_date_columns("completion_date", helpers.get_completion_date(trial)),
		"first_submitted": helpers.get_first_submitted(trial),
		"first_posted": helpers.get_first_posted(trial),
		"results_first_posted": helpers.get_results_first_posted(trial),
		"last_updated": helpers.get_last_updated(trial),
		"enrollment": enrollment.count if enrollment else None,
		"enrollment_type": enrollment.kind if enrollment else None,
		"lead_sponsor": sponsor.name if sponsor else None,
		"lead_sponsor_class": sponsor.kind if sponsor else None,
		"collaborators": [{"name": item.name, "class": item.kind} for item in helpers.get_collaborators(trial)],
		"primary_purpose": design.primary_purpose,
		"allocation": design.allocation,
		"intervention_model": design.intervention_model,
		"masking": design.masking,
		"observational_model": design.observational_model,
		"time_perspective": design.time_perspective,
		"sex": eligibility.sex,
		"minimum_age": eligibility.minimum_age,
		"maximum_age": eligibility.maximum_age,
		"conditions": helpers.get_conditions(trial),
		"countries": helpers.get_countries(trial),
		"sites": helpers.get_site_count(trial),
		"has_results": helpers.has_results(trial),
	}


def _date_columns(name, found):
	return {
		name: found.value if found else None,
		f"{name}_month_only": found.month_only if found else None,
		f"{name}_type": found.kind if found else None,
	}
