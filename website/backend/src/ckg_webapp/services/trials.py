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
from .pubmed import CANCER_TREE, MAX_TERMS, PROVISIONAL_YEARS, TermSeries, narrower_terms_sql


STORES = ("clinicaltrials", "mesh")

# The trials that count, with the year each started.
STARTED_SQL = """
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

# Trials that ended with something to report: completed, or stopped early after enrolling.
# Withdrawn trials stopped before enrolling anyone.
FINISHED = ("COMPLETED", "TERMINATED")

# What is known of a finished trial's results, by whether they are posted on
# ClinicalTrials.gov and whether a paper reports or names the trial.
RESULTS = {
	(True, True): ("posted-and-paper", "Results Posted and a Paper"),
	(True, False): ("posted", "Results Posted Only"),
	(False, True): ("paper", "A Paper Only"),
	(False, False): ("none", "Neither"),
}

# Where treatments come from. New drugs are often only supplementary concepts (UIs that
# start with C, such as pembrolizumab), which sit nowhere in the tree: they count as drugs.
TREATMENT_BRANCHES = {
	"D": "Chemicals and Drugs",
	"E": "Analytical, Diagnostic and Therapeutic Techniques, and Equipment",
}

# The fewest papers a term needs to be compared: with fewer, one trial is a high rate.
DEFAULT_MIN_PAPERS = 100

DEFAULT_TREATMENTS = 20
MAX_TREATMENTS = 50

DEFAULT_COUNTRIES = 20
MAX_COUNTRIES = 250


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


@dataclass(frozen=True)
class TermTreatments:
	ui: str
	name: str
	branch: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	provisional_from: int | None
	total: int
	counts: list[tuple[int, int]]
	with_treatment: int  # the term's trials with at least one treatment from the branch
	treatments: list[TermSeries]


@dataclass(frozen=True)
class TrialCountry:
	name: str
	total: int
	counts: list[tuple[int, int]]


@dataclass(frozen=True)
class TermCountries:
	ui: str
	name: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	provisional_from: int | None
	total: int
	counts: list[tuple[int, int]]
	with_country: int  # the term's trials that list a site
	several_countries: int  # those with sites in more than one country
	countries: list[TrialCountry]
	other_countries: int  # countries not listed


@dataclass(frozen=True)
class TermResults:
	ui: str
	name: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	provisional_from: int | None
	total: int
	counts: list[tuple[int, int]]
	groups: list[TrialGroup]


@dataclass(frozen=True)
class CancerTermTrials:
	ui: str
	name: str
	tree_numbers: list[str]
	papers: int
	trials: int


@dataclass(frozen=True)
class TrialsAndPapers:
	start_year: int
	end_year: int
	min_papers: int
	papers: int  # all cancer papers over the years
	trials: int  # all cancer trials started in them
	provisional_from: int | None
	excluded: int  # terms with trials or papers, but too few papers
	terms: list[CancerTermTrials]  # most papers first


def trial_totals(cursor, descriptors):
	"""Trials started each year with a condition in ``descriptors`` (from ``cancer_descriptors``).

	The result depends only on the stores, so callers keep it (``Database.memo``).
	"""
	newest = cursor.execute("SELECT year(max(last_updated)) FROM clinicaltrials.trials").fetchone()[0]
	rows = cursor.execute(
		f"""
		SELECT s.year, count(*)
		FROM ({STARTED_SQL}) AS s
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

	check_years(start_year, end_year)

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
		JOIN ({STARTED_SQL}) AS s ON s.nct_id = m.nct_id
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
	first, last, span = _span(years, start_year, end_year)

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


def term_trial_years(cursor):
	"""Trials started each year for every cancer term (under C04), narrower terms included.

	Returns ``{ui: {year: trials}}``. It depends only on the stores, so
	callers keep it (``Database.memo``). The terms, and what is at or below
	each, are those ``landscape.term_year_counts`` counts papers for.
	"""
	rows = cursor.execute(
		f"""
		WITH terms AS (
			SELECT DISTINCT ui FROM mesh.tree_numbers
			WHERE starts_with(tree_number, $root || '.')
		),
		pairs AS (
			SELECT DISTINCT t.ui AS term, n.ui AS narrower
			FROM mesh.tree_numbers AS t
			JOIN terms USING (ui)
			JOIN mesh.tree_numbers AS n
				ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
			UNION
			SELECT ui, ui FROM terms
		)
		SELECT pairs.term, s.year, count(DISTINCT s.nct_id)
		FROM clinicaltrials.trial_mesh AS m
		JOIN pairs ON pairs.narrower = m.ui
		JOIN ({STARTED_SQL}) AS s ON s.nct_id = m.nct_id
		WHERE m.kind = 'condition'
		GROUP BY pairs.term, s.year
		""",
		{"root": CANCER_TREE},
	).fetchall()

	counts = {}

	for ui, year, trials in rows:
		counts.setdefault(ui, {})[year] = trials

	return counts


def cancer_term_trials(terms, trial_years, paper_totals, totals, *, start_year, end_year, min_papers=DEFAULT_MIN_PAPERS):
	"""Every cancer term's papers and trials over ``start_year`` to ``end_year``.

	``terms`` comes from ``landscape.term_year_counts``, ``trial_years``
	from ``term_trial_years``, ``paper_totals`` from
	``pubmed.yearly_totals``, and ``totals`` from ``trial_totals``. A term
	is listed with at least ``min_papers`` papers, even with no trials.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
	"""
	check_years(start_year, end_year)

	def over(counts):
		return sum(count for year, count in counts.items() if start_year <= year <= end_year)

	listed = []
	excluded = 0

	for term in terms:
		papers = over(term.counts)
		trials = over(trial_years.get(term.ui, {}))

		if papers >= min_papers:
			listed.append(CancerTermTrials(ui=term.ui, name=term.name, tree_numbers=term.tree_numbers, papers=papers, trials=trials))
		elif papers or trials:
			excluded += 1

	listed.sort(key=lambda term: (-term.papers, term.ui))

	return TrialsAndPapers(
		start_year=start_year,
		end_year=end_year,
		min_papers=min_papers,
		papers=over({item.year: item.cancer_papers for item in paper_totals}),
		trials=over(totals.cancer_trials),
		provisional_from=_provisional_from(totals.newest_year),
		excluded=excluded,
		terms=listed,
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

	check_years(start_year, end_year)

	name = term_name(cursor, ui)
	group_sql, names = SPLITS[by]
	rows = cursor.execute(
		f"""
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT {group_sql} AS trial_group, s.year, count(*)
		FROM ({STARTED_SQL}) AS s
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
	first, last, span = _span(years, start_year, end_year)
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
		name=name,
		by=by,
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		provisional_from=_provisional_from(totals.newest_year),
		total=sum(group.total for group in groups),
		counts=[(year, sum(counts.get(year, 0) for counts in by_group.values())) for year in span],
		groups=groups,
	)


def term_treatments(
	cursor,
	ui,
	totals,
	*,
	branch="D",
	include_narrower=True,
	start_year=None,
	end_year=None,
	limit=DEFAULT_TREATMENTS,
):
	"""The ``limit`` treatments from ``branch`` in the most of a term's trials, per year.

	Treatments are the MeSH terms the site matched to a trial's
	interventions, as matched: they are not rolled up to broader terms, and
	a trial with several counts for each. They come with the most trials
	first. The trials, years, and ``provisional_from`` are those of
	``trials_per_year``.

	Raises:
		InvalidRequestError: An unknown branch, or ``start_year`` after ``end_year``.
		NotFoundError: The UI is not a MeSH descriptor.
	"""
	if branch not in TREATMENT_BRANCHES:
		raise InvalidRequestError(f"Not a treatment branch: {branch!r}")

	check_years(start_year, end_year)
	name = term_name(cursor, ui)

	_make_term_trials(cursor, ui, include_narrower, start_year, end_year)

	try:
		years = dict(cursor.execute("SELECT year, count(*) FROM term_trials GROUP BY year").fetchall())

		# MeSH's own name where it has one: the site's can be a year behind.
		cursor.execute(
			"""
			CREATE OR REPLACE TEMP TABLE treatment_hits AS
			SELECT DISTINCT t.nct_id, t.year, m.ui, coalesce(d.name, m.name) AS name
			FROM term_trials AS t
			JOIN clinicaltrials.trial_mesh AS m ON m.nct_id = t.nct_id AND m.kind = 'intervention'
			LEFT JOIN mesh.descriptors AS d ON d.ui = m.ui
			WHERE m.ui IN (SELECT ui FROM mesh.tree_numbers WHERE starts_with(tree_number, $branch))
				OR ($branch = 'D' AND starts_with(m.ui, 'C'))
			""",
			{"branch": branch},
		)

		with_treatment = cursor.execute("SELECT count(DISTINCT nct_id) FROM treatment_hits").fetchone()[0]

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT ui, min(name) AS name, count(DISTINCT nct_id) AS total
				FROM treatment_hits
				GROUP BY ui
				ORDER BY total DESC, name
				LIMIT $limit
			)
			SELECT top.ui, top.name, top.total, h.year, count(DISTINCT h.nct_id)
			FROM top
			JOIN treatment_hits AS h ON h.ui = top.ui
			GROUP BY top.ui, top.name, top.total, h.year
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS treatment_hits")
		cursor.execute("DROP TABLE IF EXISTS term_trials")

	first, last, span = _span(years, start_year, end_year)
	by_treatment = {}

	for treatment, treatment_name, total, year, trials in rows:
		by_treatment.setdefault((-total, treatment_name, treatment), {})[year] = trials

	return TermTreatments(
		ui=ui,
		name=name,
		branch=branch,
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		provisional_from=_provisional_from(totals.newest_year),
		total=sum(years.values()),
		counts=[(year, years.get(year, 0)) for year in span],
		with_treatment=with_treatment,
		treatments=[
			TermSeries(
				ui=treatment,
				name=treatment_name,
				total=-negative,
				counts=[(year, counts.get(year, 0)) for year in span],
			)
			for (negative, treatment_name, treatment), counts in sorted(by_treatment.items())
		],
	)


def term_countries(
	cursor,
	ui,
	totals,
	*,
	include_narrower=True,
	start_year=None,
	end_year=None,
	limit=DEFAULT_COUNTRIES,
):
	"""The ``limit`` countries with a site in the most of a term's trials, per year.

	A trial with sites in several countries counts once for each, so the
	countries add up to more than the trials. They come with the most trials
	first. A trial that lists no site counts for no country, only in the
	total. The trials, years, and ``provisional_from`` are those of
	``trials_per_year``.

	Raises:
		InvalidRequestError: ``start_year`` after ``end_year``.
		NotFoundError: The UI is not a MeSH descriptor.
	"""
	check_years(start_year, end_year)
	name = term_name(cursor, ui)
	_make_term_trials(cursor, ui, include_narrower, start_year, end_year)

	try:
		years = dict(cursor.execute("SELECT year, count(*) FROM term_trials GROUP BY year").fetchall())

		# A few of the site's names end in a space.
		cursor.execute(
			"""
			CREATE OR REPLACE TEMP TABLE country_hits AS
			SELECT DISTINCT nct_id, year, trim(country) AS name
			FROM (
				SELECT s.nct_id, s.year, unnest(t.countries) AS country
				FROM term_trials AS s
				JOIN clinicaltrials.trials AS t ON t.nct_id = s.nct_id
			)
			WHERE trim(country) <> ''
			"""
		)

		country_count = cursor.execute("SELECT count(DISTINCT name) FROM country_hits").fetchone()[0]
		with_country, several = cursor.execute(
			"""
			SELECT count(*), count(*) FILTER (WHERE countries > 1)
			FROM (SELECT count(*) AS countries FROM country_hits GROUP BY nct_id)
			"""
		).fetchone()

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT name, count(*) AS total
				FROM country_hits
				GROUP BY name
				ORDER BY total DESC, name
				LIMIT $limit
			)
			SELECT top.name, top.total, h.year, count(*)
			FROM top
			JOIN country_hits AS h ON h.name = top.name
			GROUP BY top.name, top.total, h.year
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS country_hits")
		cursor.execute("DROP TABLE IF EXISTS term_trials")

	first, last, span = _span(years, start_year, end_year)
	by_country = {}

	for country, total, year, trials in rows:
		by_country.setdefault((-total, country), {})[year] = trials

	return TermCountries(
		ui=ui,
		name=name,
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		provisional_from=_provisional_from(totals.newest_year),
		total=sum(years.values()),
		counts=[(year, years.get(year, 0)) for year in span],
		with_country=with_country,
		several_countries=several,
		countries=[
			TrialCountry(name=country, total=-negative, counts=[(year, counts.get(year, 0)) for year in span])
			for (negative, country), counts in sorted(by_country.items())
		],
		other_countries=country_count - len(by_country),
	)


def term_results(cursor, ui, totals, *, include_narrower=True, start_year=None, end_year=None):
	"""A term's finished trials, split by whether their results were reported (``RESULTS``).

	Years here are when a trial finished, not when it started: its primary
	completion, when the last person was measured for its main outcome,
	which is what the deadline for posting results counts from. Finished
	trials with no such date are left out. Papers are those that report or
	name the trial, not the earlier work its sponsor cites.

	Every group is returned, in the order of ``RESULTS`` and zeros
	included, and the groups add up to the finished trials each year.

	Raises:
		InvalidRequestError: ``start_year`` after ``end_year``.
		NotFoundError: The UI is not a MeSH descriptor.
	"""
	check_years(start_year, end_year)
	name = term_name(cursor, ui)
	_make_term_trials(cursor, ui, include_narrower, None, None)

	try:
		rows = cursor.execute(
			"""
			SELECT
				coalesce(t.has_results, false) AS posted,
				t.nct_id IN (
					SELECT nct_id FROM clinicaltrials.trial_publications WHERE type IN ('RESULT', 'DERIVED')
				) AS paper,
				year(t.primary_completion_date) AS finished,
				count(*)
			FROM term_trials AS s
			JOIN clinicaltrials.trials AS t ON t.nct_id = s.nct_id
			WHERE list_contains($finished, t.status)
				AND t.primary_completion_date <= (SELECT max(last_updated) FROM clinicaltrials.trials)
				AND ($start::INTEGER IS NULL OR year(t.primary_completion_date) >= $start)
				AND ($end::INTEGER IS NULL OR year(t.primary_completion_date) <= $end)
			GROUP BY posted, paper, finished
			""",
			{"finished": list(FINISHED), "start": start_year, "end": end_year},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS term_trials")

	by_group = {key: {} for key in RESULTS}

	for posted, paper, year, trials in rows:
		by_group[posted, paper][year] = trials

	first, last, span = _span([year for _, _, year, _ in rows], start_year, end_year)

	return TermResults(
		ui=ui,
		name=name,
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		provisional_from=_provisional_from(totals.newest_year),
		total=sum(trials for *_, trials in rows),
		counts=[(year, sum(counts.get(year, 0) for counts in by_group.values())) for year in span],
		groups=[
			TrialGroup(
				id=RESULTS[key][0],
				name=RESULTS[key][1],
				total=sum(counts.values()),
				counts=[(year, counts.get(year, 0)) for year in span],
			)
			for key, counts in by_group.items()
		],
	)


def _make_term_trials(cursor, ui, include_narrower, start_year, end_year):
	"""Put a term's trials in the temporary table ``term_trials``, for the caller to drop."""
	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE term_trials AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT s.nct_id, s.year
		FROM ({STARTED_SQL}) AS s
		WHERE s.nct_id IN (
				SELECT nct_id FROM clinicaltrials.trial_mesh
				WHERE kind = 'condition' AND ui IN (SELECT narrower FROM expanded)
			)
			AND ($start::INTEGER IS NULL OR s.year >= $start)
			AND ($end::INTEGER IS NULL OR s.year <= $end)
		""",
		{"uis": [ui], "start": start_year, "end": end_year},
	)


def check_years(start_year, end_year):
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")


def term_name(cursor, ui):
	found = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if found is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	return found[0]


def _span(years, start_year, end_year):
	"""The years asked for, or else the first to the last of ``years``: (first, last, every year between)."""
	first = start_year if start_year is not None else min(years, default=None)
	last = end_year if end_year is not None else max(years, default=None)

	return first, last, range(first, last + 1) if first is not None and last is not None else range(0)


def _provisional_from(newest_year):
	return newest_year - PROVISIONAL_YEARS + 1 if newest_year is not None else None
