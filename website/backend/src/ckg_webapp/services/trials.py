"""Clinical trials started per year for cancer terms, from the ClinicalTrials.gov store.

Only interventional studies count: those that test something on people.
Observational studies and expanded access programs are left out.

``clinicaltrials.trial_mesh`` holds the MeSH terms the site matched to
each trial's conditions. A trial is a term's when one of its conditions
is the term, or with narrower terms one at or below it, the same
explosion a term's papers use. A trial with no MeSH term for its
conditions counts for no term.

A trial counts in the year it started. Trials with no start date are
left out, and so are those due to start after the day of the data, which
is the newest ``last_updated`` in the store.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import MAX_TERMS, PROVISIONAL_YEARS, TermSeries, narrower_terms_sql


STORES = ("clinicaltrials", "mesh")

# The trials that count, with the year each started.
_STARTED_SQL = """
	SELECT nct_id, year(start_date) AS year, phases, status, lead_sponsor_class
	FROM clinicaltrials.trials
	WHERE study_type = 'INTERVENTIONAL'
		AND start_date <= (SELECT max(last_updated) FROM clinicaltrials.trials)
"""

# How trials can be split: the group each trial falls in, and every group's name.
# Each trial is in exactly one group of a split, so the groups add up to the trials.
SPLITS = {
	"phase": (
		"""
		CASE
			WHEN list_contains(phases, 'PHASE2') AND list_contains(phases, 'PHASE3') THEN 'phase-2-3'
			WHEN list_contains(phases, 'PHASE1') AND list_contains(phases, 'PHASE2') THEN 'phase-1-2'
			WHEN list_contains(phases, 'PHASE4') THEN 'phase-4'
			WHEN list_contains(phases, 'PHASE3') THEN 'phase-3'
			WHEN list_contains(phases, 'PHASE2') THEN 'phase-2'
			WHEN list_contains(phases, 'PHASE1') THEN 'phase-1'
			WHEN list_contains(phases, 'EARLY_PHASE1') THEN 'early-phase-1'
			ELSE 'none'
		END
		""",
		{
			"phase-4": "Phase 4",
			"phase-3": "Phase 3",
			"phase-2-3": "Phase 2/3",
			"phase-2": "Phase 2",
			"phase-1-2": "Phase 1/2",
			"phase-1": "Phase 1",
			"early-phase-1": "Early Phase 1",
			"none": "No Phase",
		},
	),
	"status": (
		"""
		CASE status
			WHEN 'COMPLETED' THEN 'completed'
			WHEN 'ACTIVE_NOT_RECRUITING' THEN 'active'
			WHEN 'RECRUITING' THEN 'recruiting'
			WHEN 'ENROLLING_BY_INVITATION' THEN 'recruiting'
			WHEN 'NOT_YET_RECRUITING' THEN 'not-yet-recruiting'
			WHEN 'SUSPENDED' THEN 'suspended'
			WHEN 'TERMINATED' THEN 'terminated'
			WHEN 'WITHDRAWN' THEN 'withdrawn'
			ELSE 'unknown'
		END
		""",
		{
			"completed": "Completed",
			"active": "Active, Not Recruiting",
			"recruiting": "Recruiting",
			"not-yet-recruiting": "Not Yet Recruiting",
			"suspended": "Suspended",
			"terminated": "Terminated",
			"withdrawn": "Withdrawn",
			"unknown": "Unknown",
		},
	),
	"sponsor": (
		"""
		CASE lead_sponsor_class
			WHEN 'INDUSTRY' THEN 'industry'
			WHEN 'NIH' THEN 'nih'
			WHEN 'FED' THEN 'federal'
			WHEN 'OTHER_GOV' THEN 'other-government'
			WHEN 'NETWORK' THEN 'network'
			WHEN 'OTHER' THEN 'institution'
			ELSE 'unknown'
		END
		""",
		{
			"industry": "Industry",
			"nih": "NIH",
			"federal": "Other US Federal Agencies",
			"other-government": "Other Governments",
			"network": "Research Networks",
			"institution": "Universities, Hospitals, and Foundations",
			"unknown": "Individuals and Unknown",
		},
	),
}


@dataclass(frozen=True)
class TrialTotals:
	"""Cancer trials started each year, for shares, and the newest year of the data."""

	newest_year: int | None
	cancer_trials: dict[int, int]


@dataclass(frozen=True)
class TrialsPerYear:
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	provisional_from: int | None
	series: list[TermSeries]
	cancer_trials: list[tuple[int, int]]


@dataclass(frozen=True)
class TrialGroup:
	id: str
	name: str
	total: int
	counts: list[tuple[int, int]]


@dataclass(frozen=True)
class TermTrialsBy:
	ui: str
	name: str
	by: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	provisional_from: int | None
	total: int
	counts: list[tuple[int, int]]
	groups: list[TrialGroup]


def trial_totals(cursor, descriptors):
	"""Trials started each year with a condition in ``descriptors`` (from ``cancer_descriptors``).

	The result depends only on the stores, so callers keep it (``Database.memo``).
	"""
	newest = cursor.execute("SELECT year(max(last_updated)) FROM clinicaltrials.trials").fetchone()[0]
	rows = cursor.execute(
		f"""
		SELECT s.year, count(*)
		FROM ({_STARTED_SQL}) AS s
		WHERE s.nct_id IN (
			SELECT nct_id FROM clinicaltrials.trial_mesh
			WHERE kind = 'condition' AND ui IN (SELECT unnest($descriptors))
		)
		GROUP BY s.year
		""",
		{"descriptors": descriptors},
	).fetchall()

	return TrialTotals(newest_year=newest, cancer_trials=dict(rows))


def trials_per_year(cursor, uis, totals, *, include_narrower=True, start_year=None, end_year=None):
	"""Trials started per year for each MeSH descriptor in ``uis``, and all cancer trials beside them.

	Every year from ``start_year`` to ``end_year`` gets a count, zeros
	included. Without them the range is the first to the last year any of
	the terms has a trial. ``totals`` comes from ``trial_totals``.
	``provisional_from`` is the first of the newest ``PROVISIONAL_YEARS``
	years of the data, whatever range is asked: many trials are registered
	after they start.

	Raises:
		InvalidRequestError: No terms, too many, or ``start_year`` after ``end_year``.
		NotFoundError: A UI is not a MeSH descriptor.
	"""
	uis = list(dict.fromkeys(uis))

	if not uis:
		raise InvalidRequestError("Give at least one term")

	if len(uis) > MAX_TERMS:
		raise InvalidRequestError(f"Give at most {MAX_TERMS} terms, not {len(uis)}")

	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	names = dict(
		cursor.execute("SELECT ui, name FROM mesh.descriptors WHERE ui IN (SELECT unnest($uis))", {"uis": uis}).fetchall()
	)
	missing = [ui for ui in uis if ui not in names]

	if missing:
		raise NotFoundError(f"Not a MeSH descriptor: {', '.join(missing)}")

	rows = cursor.execute(
		f"""
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT e.term, s.year, count(DISTINCT s.nct_id)
		FROM expanded AS e
		JOIN clinicaltrials.trial_mesh AS m ON m.ui = e.narrower AND m.kind = 'condition'
		JOIN ({_STARTED_SQL}) AS s ON s.nct_id = m.nct_id
		WHERE ($start::INTEGER IS NULL OR s.year >= $start)
			AND ($end::INTEGER IS NULL OR s.year <= $end)
		GROUP BY e.term, s.year
		""",
		{"uis": uis, "start": start_year, "end": end_year},
	).fetchall()

	by_term = {ui: {} for ui in uis}

	for ui, year, trials in rows:
		by_term[ui][year] = trials

	years = [year for counts in by_term.values() for year in counts]
	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = range(first, last + 1) if first is not None and last is not None else range(0)

	return TrialsPerYear(
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		provisional_from=_provisional_from(totals.newest_year),
		series=[
			TermSeries(
				ui=ui,
				name=names[ui],
				# Each trial starts in one year, so the yearly counts add up to distinct trials.
				total=sum(by_term[ui].values()),
				counts=[(year, by_term[ui].get(year, 0)) for year in span],
			)
			for ui in uis
		],
		cancer_trials=[(year, totals.cancer_trials.get(year, 0)) for year in span],
	)


def term_trials_by(cursor, ui, by, totals, *, include_narrower=True, start_year=None, end_year=None):
	"""A term's trials started per year, split by phase, status, or sponsor (``SPLITS``).

	Every group of the split is returned, in its order there and zeros
	included, and the groups add up to the term's trials each year. The
	trials, years, and ``provisional_from`` are those of ``trials_per_year``.

	Raises:
		InvalidRequestError: ``by`` is not a split, or ``start_year`` is after ``end_year``.
		NotFoundError: The UI is not a MeSH descriptor.
	"""
	if by not in SPLITS:
		raise InvalidRequestError(f"by must be one of {', '.join(SPLITS)}, not {by!r}")

	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	found = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if found is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	group_sql, names = SPLITS[by]
	rows = cursor.execute(
		f"""
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT {group_sql} AS trial_group, s.year, count(*)
		FROM ({_STARTED_SQL}) AS s
		WHERE s.nct_id IN (
				SELECT nct_id FROM clinicaltrials.trial_mesh
				WHERE kind = 'condition' AND ui IN (SELECT narrower FROM expanded)
			)
			AND ($start::INTEGER IS NULL OR s.year >= $start)
			AND ($end::INTEGER IS NULL OR s.year <= $end)
		GROUP BY trial_group, s.year
		""",
		{"uis": [ui], "start": start_year, "end": end_year},
	).fetchall()

	by_group = {group: {} for group in names}

	for group, year, trials in rows:
		by_group[group][year] = trials

	years = [year for counts in by_group.values() for year in counts]
	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = range(first, last + 1) if first is not None and last is not None else range(0)
	groups = [
		TrialGroup(
			id=group,
			name=names[group],
			total=sum(counts.values()),
			counts=[(year, counts.get(year, 0)) for year in span],
		)
		for group, counts in by_group.items()
	]

	return TermTrialsBy(
		ui=ui,
		name=found[0],
		by=by,
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		provisional_from=_provisional_from(totals.newest_year),
		total=sum(group.total for group in groups),
		counts=[(year, sum(counts.get(year, 0) for counts in by_group.values())) for year in span],
		groups=groups,
	)


def _provisional_from(newest_year):
	return newest_year - PROVISIONAL_YEARS + 1 if newest_year is not None else None
