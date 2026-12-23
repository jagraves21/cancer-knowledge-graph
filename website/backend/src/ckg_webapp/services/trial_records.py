"""Single clinical trials: a term's trials as a list, and everything about one of them.

The list has the trials ``trials_per_year`` counts for the term. One trial
comes with the papers and grants tied to it, from ``trial_publications`` and
``trial_grants``. Papers the sponsor cites only as background are left out,
since they are not about the trial.

Papers get their year and journal from the PubMed store, and grants their
title from the RePORTER store, when those are open.

An NIH project's trials are those whose sponsor lists the project's number
(``clinicaltrials.trial_grants``) and those RePORTER ties to it
(``reporter.clinical_studies``). Each source has links the other lacks.
"""

from dataclasses import dataclass
from datetime import date

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import narrower_terms_sql
from .trials import SPLITS, STARTED_SQL, check_years, term_name


DEFAULT_TRIALS = 25
MAX_TRIALS = 100

DEFAULT_TRIAL_PAPERS = 25
MAX_TRIAL_PAPERS = 100

DEFAULT_PROJECT_TRIALS = 25
MAX_PROJECT_TRIALS = 100

# The site's codes whose names are not just the code in title case.
CODE_NAMES = {
	"ACTIVE_NOT_RECRUITING": "Active, Not Recruiting",
	"ENROLLING_BY_INVITATION": "Enrolling by Invitation",
	"APPROVED_FOR_MARKETING": "Approved for Marketing",
	"ECT": "Education, Counseling, or Training",
}

_PHASE_SQL, _PHASE_NAMES = SPLITS["phase"]
_STATUS_SQL, _STATUS_NAMES = SPLITS["status"]


@dataclass(frozen=True)
class TrialDate:
	day: date
	month_only: bool  # the site gives only the month, and day is its first
	estimated: bool


@dataclass(frozen=True)
class TrialSummary:
	nct_id: str
	title: str | None
	phase: str
	status: str | None
	start: TrialDate
	sponsor: str | None
	enrollment: int | None
	enrollment_estimated: bool
	has_results: bool


@dataclass(frozen=True)
class TermTrials:
	ui: str
	name: str
	include_narrower: bool
	start_year: int | None
	end_year: int | None
	phase: str | None
	status: str | None
	total: int
	offset: int
	trials: list[TrialSummary]  # latest start first


@dataclass(frozen=True)
class TrialTreatment:
	type: str | None
	name: str


@dataclass(frozen=True)
class TrialPaper:
	pmid: int
	reports_results: bool  # the sponsor says so; otherwise PubMed names the trial
	year: int | None
	journal: str | None


@dataclass(frozen=True)
class TrialGrant:
	grant_id: str
	agency: str | None
	core_project_num: str | None
	in_reporter: bool  # the RePORTER store has the project
	title: str | None


@dataclass(frozen=True)
class Trial:
	nct_id: str
	title: str | None
	official_title: str | None
	acronym: str | None
	study_type: str | None
	phase: str | None  # None for studies that are not interventional
	purpose: str | None
	status: str | None
	why_stopped: str | None
	start: TrialDate | None
	primary_completion: TrialDate | None
	completion: TrialDate | None
	sponsor: str | None
	collaborators: list[str]
	enrollment: int | None
	enrollment_estimated: bool
	conditions: list[str]
	countries: list[str]
	sites: int | None
	has_results: bool
	treatments: list[TrialTreatment]
	grants: list[TrialGrant]
	papers_total: int
	offset: int
	papers: list[TrialPaper]  # newest first


@dataclass(frozen=True)
class ProjectTrial:
	nct_id: str
	title: str | None
	phase: str | None  # None when the ClinicalTrials.gov store does not have the trial
	status: str | None
	start: TrialDate | None
	in_clinicaltrials: bool
	listed_by_sponsor: bool  # ClinicalTrials.gov has the project's number on the trial
	listed_by_reporter: bool


@dataclass(frozen=True)
class ProjectTrials:
	core_project_num: str
	total: int
	other_studies: int  # observational studies and expanded access programs, not in the total
	offset: int
	trials: list[ProjectTrial]  # latest start first, trials with no known start last


def term_trials(
	cursor,
	ui,
	*,
	include_narrower=True,
	start_year=None,
	end_year=None,
	phase=None,
	status=None,
	limit=DEFAULT_TRIALS,
	offset=0,
):
	"""The term's trials, latest start first, ``limit`` from ``offset``.

	``phase`` and ``status`` keep only the trials in that group of the
	split (``SPLITS``), so the total matches what ``term_trials_by`` counts.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``, or an unknown phase or status.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	check_years(start_year, end_year)

	for option, value, names in (("phase", phase, _PHASE_NAMES), ("status", status, _STATUS_NAMES)):
		if value is not None and value not in names:
			raise InvalidRequestError(f"{option} must be one of {', '.join(names)}, not {value!r}")

	name = term_name(cursor, ui)

	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE listed_trials AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT s.nct_id
		FROM ({STARTED_SQL}) AS s
		WHERE s.nct_id IN (
				SELECT nct_id FROM clinicaltrials.trial_mesh
				WHERE kind = 'condition' AND ui IN (SELECT narrower FROM expanded)
			)
			AND ($start::INTEGER IS NULL OR s.year >= $start)
			AND ($end::INTEGER IS NULL OR s.year <= $end)
			AND ($phase::VARCHAR IS NULL OR {_PHASE_SQL} = $phase)
			AND ($status::VARCHAR IS NULL OR {_STATUS_SQL} = $status)
		""",
		{"uis": [ui], "start": start_year, "end": end_year, "phase": phase, "status": status},
	)

	try:
		total = cursor.execute("SELECT count(*) FROM listed_trials").fetchone()[0]
		rows = cursor.execute(
			f"""
			SELECT nct_id, brief_title, {_PHASE_SQL}, status,
				start_date, start_date_month_only, start_date_type,
				lead_sponsor, enrollment, enrollment_type, has_results
			FROM clinicaltrials.trials
			WHERE nct_id IN (SELECT nct_id FROM listed_trials)
			ORDER BY start_date DESC, nct_id DESC
			LIMIT $limit OFFSET $offset
			""",
			{"limit": limit, "offset": offset},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS listed_trials")

	return TermTrials(
		ui=ui,
		name=name,
		include_narrower=include_narrower,
		start_year=start_year,
		end_year=end_year,
		phase=phase,
		status=status,
		total=total,
		offset=offset,
		trials=[
			TrialSummary(
				nct_id=nct_id,
				title=title,
				phase=_PHASE_NAMES[phase],
				status=_code_name(status),
				start=_trial_date(day, month_only, kind),
				sponsor=sponsor,
				enrollment=enrollment,
				enrollment_estimated=enrollment_type == "ESTIMATED",
				has_results=bool(has_results),
			)
			for (
				nct_id, title, phase, status, day, month_only, kind, sponsor, enrollment, enrollment_type, has_results,
			) in rows
		],
	)


def trial(cursor, nct_id, *, pubmed=True, reporter=True, limit=DEFAULT_TRIAL_PAPERS, offset=0):
	"""One trial of any study type, with ``limit`` of its papers from ``offset``.

	``nct_id`` can also be one of the trial's older or duplicate IDs.
	``pubmed`` and ``reporter`` say whether those stores are open.

	Raises:
		NotFoundError: The store has no such trial.
	"""
	row = cursor.execute(
		f"""
		SELECT nct_id, brief_title, official_title, acronym, study_type, {_PHASE_SQL}, primary_purpose, status, why_stopped,
			start_date, start_date_month_only, start_date_type,
			primary_completion_date, primary_completion_date_month_only, primary_completion_date_type,
			completion_date, completion_date_month_only, completion_date_type,
			lead_sponsor, list_transform(collaborators, lambda c: c.name), enrollment, enrollment_type,
			conditions, countries, sites, has_results
		FROM clinicaltrials.trials
		WHERE nct_id = $nct_id OR list_contains(nct_id_aliases, $nct_id)
		ORDER BY nct_id = $nct_id DESC
		LIMIT 1
		""",
		{"nct_id": nct_id},
	).fetchone()

	if row is None:
		raise NotFoundError(f"Not a trial in the ClinicalTrials.gov store: {nct_id}")

	(
		found, title, official_title, acronym, study_type, phase, purpose, status, why_stopped,
		start, start_month_only, start_type,
		primary, primary_month_only, primary_type,
		completion, completion_month_only, completion_type,
		sponsor, collaborators, enrollment, enrollment_type,
		conditions, countries, sites, has_results,
	) = row  # fmt: skip

	treatments = cursor.execute(
		"SELECT type, name FROM clinicaltrials.trial_interventions WHERE nct_id = $nct_id ORDER BY position",
		{"nct_id": found},
	).fetchall()
	papers_total = cursor.execute(
		"SELECT count(DISTINCT pmid) FROM clinicaltrials.trial_publications WHERE nct_id = $nct_id AND type <> 'BACKGROUND'",
		{"nct_id": found},
	).fetchone()[0]

	return Trial(
		nct_id=found,
		title=title,
		official_title=official_title,
		acronym=acronym,
		study_type=_code_name(study_type),
		phase=_PHASE_NAMES[phase] if study_type == "INTERVENTIONAL" else None,
		purpose=_code_name(purpose),
		status=_code_name(status),
		why_stopped=why_stopped,
		start=_trial_date(start, start_month_only, start_type),
		primary_completion=_trial_date(primary, primary_month_only, primary_type),
		completion=_trial_date(completion, completion_month_only, completion_type),
		sponsor=sponsor,
		collaborators=collaborators or [],
		enrollment=enrollment,
		enrollment_estimated=enrollment_type == "ESTIMATED",
		conditions=conditions or [],
		countries=countries or [],
		sites=sites,
		has_results=bool(has_results),
		treatments=[TrialTreatment(type=_code_name(kind), name=name) for kind, name in treatments],
		grants=_grants(cursor, found, reporter),
		papers_total=papers_total,
		offset=offset,
		papers=_papers(cursor, found, pubmed, limit, offset),
	)


def project_trials(cursor, core_project_num, *, clinicaltrials=True, limit=DEFAULT_PROJECT_TRIALS, offset=0):
	"""The trials tied to the NIH project ``core_project_num``, ``limit`` from ``offset``.

	Without the ClinicalTrials.gov store (``clinicaltrials`` false), the
	trials are only RePORTER's, with the title and status it gives them, and
	studies of other types cannot be told apart. A project with no trials,
	or that does not exist, has an empty list.
	"""
	listed = """
		SELECT nct_id, study_title, study_status, false AS by_sponsor, true AS by_reporter
		FROM reporter.clinical_studies
		WHERE core_project_num = $number
	"""

	if clinicaltrials:
		listed += """
			UNION ALL
			SELECT nct_id, NULL, NULL, true, false
			FROM clinicaltrials.trial_grants
			WHERE core_project_num = $number
		"""
		# RePORTER can still have a trial under an older ID.
		found = f"""
			SELECT nct_id AS listed_id, nct_id, study_type, brief_title, {_PHASE_SQL} AS phase, status,
				start_date, start_date_month_only, start_date_type
			FROM clinicaltrials.trials
			WHERE nct_id IN (SELECT nct_id FROM listed)
			UNION ALL
			SELECT unnest(nct_id_aliases), nct_id, study_type, brief_title, {_PHASE_SQL}, status,
				start_date, start_date_month_only, start_date_type
			FROM clinicaltrials.trials
			WHERE list_has_any(nct_id_aliases, (SELECT list(nct_id) FROM listed))
		"""
	else:
		found = """
			SELECT NULL::VARCHAR AS listed_id, NULL::VARCHAR AS nct_id, NULL AS study_type, NULL AS brief_title, NULL AS phase, NULL AS status,
				NULL::DATE AS start_date, NULL AS start_date_month_only, NULL AS start_date_type
			WHERE false
		"""

	rows = cursor.execute(
		f"""
		WITH listed AS MATERIALIZED ({listed}),
		found AS ({found})
		SELECT
			coalesce(f.nct_id, l.nct_id) AS id,
			coalesce(any_value(f.brief_title), any_value(l.study_title)),
			any_value(f.phase),
			coalesce(any_value(f.status), replace(replace(any_value(l.study_status), ',', ''), ' ', '_')),
			any_value(f.start_date) AS start_date,
			any_value(f.start_date_month_only),
			any_value(f.start_date_type),
			any_value(f.study_type),
			count(f.nct_id) > 0,
			bool_or(l.by_sponsor),
			bool_or(l.by_reporter)
		FROM listed AS l
		LEFT JOIN found AS f ON f.listed_id = l.nct_id
		GROUP BY id
		ORDER BY start_date DESC NULLS LAST, id DESC
		""",
		{"number": core_project_num},
	).fetchall()

	trials = [
		ProjectTrial(
			nct_id=nct_id,
			title=title,
			phase=_PHASE_NAMES.get(phase),
			status=_code_name(status),
			start=_trial_date(day, month_only, kind),
			in_clinicaltrials=in_store,
			listed_by_sponsor=by_sponsor,
			listed_by_reporter=by_reporter,
		)
		for nct_id, title, phase, status, day, month_only, kind, study_type, in_store, by_sponsor, by_reporter in rows
		if study_type is None or study_type == "INTERVENTIONAL"
	]

	return ProjectTrials(
		core_project_num=core_project_num,
		total=len(trials),
		other_studies=len(rows) - len(trials),
		offset=offset,
		trials=trials[offset : offset + limit],
	)


def _papers(cursor, nct_id, pubmed, limit, offset):
	columns, join = ("a.year, a.journal", "LEFT JOIN pubmed.articles AS a USING (pmid)") if pubmed else ("NULL AS year, NULL", "")
	rows = cursor.execute(
		f"""
		SELECT p.pmid, p.reports_results, {columns}
		FROM (
			SELECT pmid, bool_or(type = 'RESULT') AS reports_results
			FROM clinicaltrials.trial_publications
			WHERE nct_id = $nct_id AND type <> 'BACKGROUND'
			GROUP BY pmid
		) AS p
		{join}
		-- PMIDs grow over time, so they order the papers whose year is not known.
		ORDER BY p.pmid DESC
		LIMIT $limit OFFSET $offset
		""",
		{"nct_id": nct_id, "limit": limit, "offset": offset},
	).fetchall()

	return [TrialPaper(pmid=pmid, reports_results=results, year=year, journal=journal) for pmid, results, year, journal in rows]


def _grants(cursor, nct_id, reporter):
	rows = cursor.execute(
		"""
		SELECT DISTINCT grant_id, type, core_project_num
		FROM clinicaltrials.trial_grants
		WHERE nct_id = $nct_id
		ORDER BY core_project_num IS NULL, grant_id
		""",
		{"nct_id": nct_id},
	).fetchall()
	numbers = [number for _, _, number in rows if number is not None]
	titles = {}

	if reporter and numbers:
		titles = dict(
			cursor.execute(
				"""
				SELECT core_project_num, arg_max(title, fiscal_year)
				FROM reporter.projects
				WHERE core_project_num IN (SELECT unnest($numbers)) AND subproject_id IS NULL
				GROUP BY core_project_num
				""",
				{"numbers": numbers},
			).fetchall()
		)

	return [
		TrialGrant(
			grant_id=grant_id,
			agency=None if agency == "OTHER_GRANT" else agency,
			core_project_num=number,
			in_reporter=number in titles,
			title=titles.get(number),
		)
		for grant_id, agency, number in rows
	]


def _trial_date(day, month_only, kind):
	if day is None:
		return None

	return TrialDate(day=day, month_only=bool(month_only), estimated=kind == "ESTIMATED")


def _code_name(code):
	return None if code is None else CODE_NAMES.get(code, code.replace("_", " ").title())
