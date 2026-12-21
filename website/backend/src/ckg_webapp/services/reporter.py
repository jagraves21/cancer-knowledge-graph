"""NIH's dollars per fiscal year, from the RePORTER store, in all and for a cancer term.

``reporter.projects`` has one row per award per fiscal year. A center
grant's parts (subprojects) have rows of their own, but their parent's
``total_cost`` and ``funding_ics`` already include them, so only rows
without a ``subproject_id`` are summed: each dollar counts once.

``total_cost`` is what an award got that year. ``funding_ics`` splits it
among the institutes that paid for it, by acronym, such as NCI.

A project has no MeSH terms of its own; its papers do. So a term's
dollars are traced through papers (``term_dollars``): in each fiscal year,
a project's dollars are shared equally among all the papers it lists in
the PubMed store, whatever their year, and each paper's share is split
among its cancer terms. A term gets the part of each paper's share that
falls on it: with narrower terms, the paper's cancer terms at or below it.
Every dollar goes to at most one place per paper, so terms that do not
overlap in the tree add up, and Neoplasms gets the dollars of every paper
whose cancer terms all sit under C04.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import CANCER_TREE, narrower_terms_sql


STORES = ("reporter",)

TERM_STORES = ("pubmed", "mesh", "reporter")

DEFAULT_INSTITUTES = 8
MAX_INSTITUTES = 30


@dataclass(frozen=True)
class InstituteSeries:
	name: str
	total: int
	dollars: list[tuple[int, int]]  # fiscal year, dollars


@dataclass(frozen=True)
class DollarsPerYear:
	start_year: int | None
	end_year: int | None
	total: int
	dollars: list[tuple[int, int, int]]  # fiscal year, dollars, awards
	institutes: list[InstituteSeries]
	other_institutes: int  # institutes not listed


def dollars_per_year(cursor, *, start_year=None, end_year=None, limit=DEFAULT_INSTITUTES):
	"""NIH's dollars and awards per fiscal year, and the ``limit`` institutes that paid the most.

	Every fiscal year from ``start_year`` to ``end_year`` gets an entry,
	zeros included; without them the range is the first to the last year
	in the store. Institutes come with the most dollars first.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	where = """
		subproject_id IS NULL
		AND fiscal_year IS NOT NULL
		AND ($start::INTEGER IS NULL OR fiscal_year >= $start)
		AND ($end::INTEGER IS NULL OR fiscal_year <= $end)
	"""
	span_params = {"start": start_year, "end": end_year}

	years = {
		year: (int(dollars or 0), awards)
		for year, dollars, awards in cursor.execute(
			f"""
			SELECT fiscal_year, sum(total_cost), count(*)
			FROM reporter.projects
			WHERE {where}
			GROUP BY fiscal_year
			""",
			span_params,
		).fetchall()
	}

	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE institute_dollars AS
		SELECT fiscal_year, funding.ic AS name, sum(funding.amount) AS dollars
		FROM (
			SELECT fiscal_year, unnest(funding_ics) AS funding
			FROM reporter.projects
			WHERE {where}
		)
		WHERE funding.ic IS NOT NULL AND funding.amount IS NOT NULL
		GROUP BY ALL
		""",
		span_params,
	)

	try:
		institute_count = cursor.execute("SELECT count(DISTINCT name) FROM institute_dollars").fetchone()[0]

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT name, sum(dollars) AS total
				FROM institute_dollars
				GROUP BY name
				ORDER BY total DESC, name
				LIMIT $limit
			)
			SELECT top.name, top.total, d.fiscal_year, d.dollars
			FROM top
			JOIN institute_dollars AS d ON d.name = top.name
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS institute_dollars")

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None else []

	institutes = {}

	for name, total, year, dollars in rows:
		institutes.setdefault(name, (int(total), {}))[1][year] = int(dollars)

	series = [
		InstituteSeries(name=name, total=total, dollars=[(year, by_year.get(year, 0)) for year in span])
		for name, (total, by_year) in institutes.items()
	]
	series.sort(key=lambda item: (-item.total, item.name))

	dollars = [(year, *years.get(year, (0, 0))) for year in span]

	return DollarsPerYear(
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		total=sum(amount for _, amount, _ in dollars),
		dollars=dollars,
		institutes=series,
		other_institutes=institute_count - len(series),
	)


@dataclass(frozen=True)
class TermDollars:
	ui: str
	name: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	total: int
	papers: int  # the term's papers that some project lists
	projects: int  # projects with dollars for the term in the range
	dollars: list[tuple[int, int, int]]  # fiscal year, dollars, projects


def cancer_descriptors(cursor):
	"""Every cancer descriptor's UI, sorted: at or below any tree number of a term under C04.

	This is the same explosion a term's papers use, so Adenocarcinoma of
	Lung, which sits only under Lung Neoplasms' place in C08, counts. It
	depends only on the MeSH store, so callers keep it (``Database.memo``).
	"""
	rows = cursor.execute(
		"""
		WITH cancer_terms AS (
			SELECT DISTINCT ui FROM mesh.tree_numbers
			WHERE tree_number = $root OR starts_with(tree_number, $root || '.')
		)
		SELECT DISTINCT n.ui
		FROM mesh.tree_numbers AS t
		JOIN cancer_terms USING (ui)
		JOIN mesh.tree_numbers AS n
			ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
		ORDER BY n.ui
		""",
		{"root": CANCER_TREE},
	).fetchall()

	return [ui for (ui,) in rows]


def term_dollars(cursor, ui, *, include_narrower=True, major_only=False, start_year=None, end_year=None, cancer=None):
	"""NIH's dollars for a cancer term per fiscal year, traced through the papers projects list.

	Dollars are rounded to whole dollars per year after sharing. Every
	fiscal year from ``start_year`` to ``end_year`` gets an entry, zeros
	included; without them the range is the first to the last year the
	term has dollars. With ``major_only``, a paper's cancer terms are only
	its major topics, for the term and for the split alike. A term outside
	the cancer tree gets no dollars. ``cancer`` is ``cancer_descriptors``,
	worked out here when not given.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	params = {"uis": [ui], "root": CANCER_TREE, "major_only": major_only, "start": start_year, "end": end_year}

	if cancer is None:
		cancer = cancer_descriptors(cursor)

	# Each paper's weight: the part of its cancer terms that falls on the term.
	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE term_weights AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)}),
		cancer_descriptors AS (SELECT unnest($cancer) AS ui),
		term_headings AS (
			SELECT DISTINCT e.narrower AS ui
			FROM expanded AS e
			JOIN cancer_descriptors AS c ON c.ui = e.narrower
		),
		hits AS (
			SELECT a.pmid, count(DISTINCT a.ui) AS hits
			FROM pubmed.article_mesh AS a
			JOIN term_headings USING (ui)
			WHERE NOT $major_only OR a.major
			GROUP BY a.pmid
		)
		SELECT h.pmid, h.hits / count(DISTINCT a.ui) AS weight
		FROM hits AS h
		JOIN pubmed.article_mesh AS a ON a.pmid = h.pmid
		JOIN cancer_descriptors AS c ON c.ui = a.ui
		WHERE NOT $major_only OR a.major
		GROUP BY h.pmid, h.hits
		""",
		{"uis": [ui], "cancer": cancer, "major_only": major_only},
	)

	try:
		# Each project's fraction of its dollars that goes to the term: its
		# papers' weights over all its papers in the PubMed store.
		cursor.execute(
			"""
			CREATE OR REPLACE TEMP TABLE term_projects AS
			WITH project_weights AS (
				SELECT l.core_project_num, sum(w.weight) AS weight
				FROM reporter.project_publications AS l
				JOIN term_weights AS w USING (pmid)
				GROUP BY l.core_project_num
			),
			project_papers AS (
				SELECT l.core_project_num, count(DISTINCT l.pmid) AS papers
				FROM reporter.project_publications AS l
				JOIN pubmed.articles AS p ON p.pmid = l.pmid
				WHERE l.core_project_num IN (SELECT core_project_num FROM project_weights)
				GROUP BY l.core_project_num
			)
			SELECT w.core_project_num, w.weight / n.papers AS fraction
			FROM project_weights AS w
			JOIN project_papers AS n USING (core_project_num)
			"""
		)

		papers = cursor.execute(
			"""
			SELECT count(DISTINCT w.pmid)
			FROM term_weights AS w
			JOIN reporter.project_publications AS l USING (pmid)
			"""
		).fetchone()[0]

		rows = cursor.execute(
			"""
			SELECT p.fiscal_year, sum(p.total_cost * t.fraction), count(DISTINCT p.core_project_num)
			FROM reporter.projects AS p
			JOIN term_projects AS t USING (core_project_num)
			WHERE p.subproject_id IS NULL
				AND p.fiscal_year IS NOT NULL
				AND p.total_cost IS NOT NULL
				AND ($start::INTEGER IS NULL OR p.fiscal_year >= $start)
				AND ($end::INTEGER IS NULL OR p.fiscal_year <= $end)
			GROUP BY p.fiscal_year
			""",
			{"start": start_year, "end": end_year},
		).fetchall()

		projects = cursor.execute(
			"""
			SELECT count(DISTINCT p.core_project_num)
			FROM reporter.projects AS p
			JOIN term_projects AS t USING (core_project_num)
			WHERE p.subproject_id IS NULL
				AND p.total_cost IS NOT NULL
				AND ($start::INTEGER IS NULL OR p.fiscal_year >= $start)
				AND ($end::INTEGER IS NULL OR p.fiscal_year <= $end)
			""",
			{"start": start_year, "end": end_year},
		).fetchone()[0]
	finally:
		cursor.execute("DROP TABLE IF EXISTS term_projects")
		cursor.execute("DROP TABLE IF EXISTS term_weights")

	years = {year: (round(amount), count) for year, amount, count in rows}

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None else []

	dollars = [(year, *years.get(year, (0, 0))) for year in span]

	return TermDollars(
		ui=ui,
		name=row[0],
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		include_narrower=include_narrower,
		major_only=major_only,
		total=sum(amount for _, amount, _ in dollars),
		papers=papers,
		projects=projects,
		dollars=dollars,
	)
