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

from contextlib import contextmanager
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


def make_term_weights(cursor, ui, *, include_narrower, major_only, cancer):
	"""Make the temp table ``term_weights`` (pmid, weight): the part of each paper's cancer terms that falls on the term.

	The caller drops it.
	"""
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


@contextmanager
def _term_projects(cursor, ui, *, include_narrower, major_only, cancer):
	"""Make the temp tables ``term_weights`` (pmid, weight) and ``term_projects`` (core_project_num, fraction).

	A project's fraction is the part of its dollars that goes to the
	term: its papers' weights over all its papers in the PubMed store.
	The tables are dropped on the way out.
	"""
	if cancer is None:
		cancer = cancer_descriptors(cursor)

	try:
		make_term_weights(cursor, ui, include_narrower=include_narrower, major_only=major_only, cancer=cancer)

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

		yield
	finally:
		cursor.execute("DROP TABLE IF EXISTS term_projects")
		cursor.execute("DROP TABLE IF EXISTS term_weights")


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

	with _term_projects(cursor, ui, include_narrower=include_narrower, major_only=major_only, cancer=cancer):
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


# Ways to split a term's dollars (term_dollars_by).
SPLITS = ("institute", "kind", "activity", "award")

# Kinds of grant, from the activity code's first letters, in the order shown.
GRANT_KINDS = (
	("research", "Research Projects"),
	("centers", "Centers and Program Projects"),
	("cooperative", "Cooperative Agreements"),
	("small_business", "Small Business"),
	("training", "Training and Careers"),
	("intramural", "Intramural Research"),
	("contracts", "Contracts"),
	("other", "Other"),
)

GRANT_KIND_SQL = """
	CASE
		WHEN p.activity IN ('R41', 'R42', 'R43', 'R44', 'U43', 'U44', 'SB1') THEN 'small_business'
		WHEN p.activity LIKE 'R%' OR p.activity LIKE 'DP%' THEN 'research'
		WHEN p.activity LIKE 'P%' THEN 'centers'
		WHEN p.activity LIKE 'U%' THEN 'cooperative'
		WHEN p.activity LIKE 'T%' OR p.activity LIKE 'F%' OR p.activity LIKE 'K%' OR p.activity LIKE 'D%' THEN 'training'
		WHEN p.activity LIKE 'Z%' THEN 'intramural'
		WHEN p.activity LIKE 'N%' OR p.activity LIKE 'Y%' THEN 'contracts'
		ELSE 'other'
	END
"""

# Award types, from RePORTER's application type, in the order shown.
AWARD_TYPES = (
	("new", "New Awards"),
	("renewal", "Renewals"),
	("continuing", "Continuing Years"),
	("other", "Supplements and Other Changes"),
)

AWARD_TYPE_SQL = """
	CASE p.application_type
		WHEN '1' THEN 'new'
		WHEN '2' THEN 'renewal'
		WHEN '5' THEN 'continuing'
		ELSE 'other'
	END
"""

DEFAULT_GROUPS = 8
MAX_GROUPS = 30


@dataclass(frozen=True)
class DollarGroup:
	key: str
	name: str
	total: int
	dollars: list[tuple[int, int]]  # fiscal year, dollars


@dataclass(frozen=True)
class TermDollarsBy:
	ui: str
	name: str
	by: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	total: int
	groups: list[DollarGroup]
	other_total: int
	other_dollars: list[tuple[int, int]]  # fiscal year, dollars in no listed group
	other_groups: int  # groups folded into the other dollars


def term_dollars_by(
	cursor,
	ui,
	by,
	*,
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_GROUPS,
	cancer=None,
):
	"""A term's dollars (as ``term_dollars``) per fiscal year, split ``by`` one of ``SPLITS``.

	- ``institute``: the institutes that paid for each award, by their
	  shares of it (``funding_ics``), the ``limit`` that paid most first.
	- ``kind``: the kind of grant, from the activity code (``GRANT_KINDS``).
	- ``activity``: the activity code itself, such as R01 or P30, the
	  ``limit`` with the most dollars first.
	- ``award``: new, renewal, continuing, or other (``AWARD_TYPES``).

	The groups and ``other_dollars`` add up to the term's dollars each
	year. For institutes, ``other_dollars`` also holds any part of an
	award no institute is recorded as paying.

	Raises:
		InvalidRequestError: ``by`` is not one of ``SPLITS``, or ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if by not in SPLITS:
		raise InvalidRequestError(f"by must be one of {', '.join(SPLITS)}, not {by!r}")

	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	where = """
		p.subproject_id IS NULL
		AND p.fiscal_year IS NOT NULL
		AND p.total_cost IS NOT NULL
		AND ($start::INTEGER IS NULL OR p.fiscal_year >= $start)
		AND ($end::INTEGER IS NULL OR p.fiscal_year <= $end)
	"""
	params = {"start": start_year, "end": end_year}

	if by == "institute":
		grouped = f"""
			SELECT p.fiscal_year, p.funding.ic AS key, sum(p.funding.amount * t.fraction) AS dollars
			FROM (
				SELECT p.fiscal_year, p.core_project_num, unnest(p.funding_ics) AS funding
				FROM reporter.projects AS p
				WHERE {where}
			) AS p
			JOIN term_projects AS t USING (core_project_num)
			WHERE p.funding.ic IS NOT NULL AND p.funding.amount IS NOT NULL
			GROUP BY ALL
		"""
	else:
		key = {"kind": GRANT_KIND_SQL, "activity": "p.activity", "award": AWARD_TYPE_SQL}[by]
		grouped = f"""
			SELECT p.fiscal_year, {key} AS key, sum(p.total_cost * t.fraction) AS dollars
			FROM reporter.projects AS p
			JOIN term_projects AS t USING (core_project_num)
			WHERE {where}
			GROUP BY ALL
		"""

	with _term_projects(cursor, ui, include_narrower=include_narrower, major_only=major_only, cancer=cancer):
		totals = cursor.execute(
			f"""
			SELECT p.fiscal_year, sum(p.total_cost * t.fraction)
			FROM reporter.projects AS p
			JOIN term_projects AS t USING (core_project_num)
			WHERE {where}
			GROUP BY p.fiscal_year
			""",
			params,
		).fetchall()

		rows = cursor.execute(grouped, params).fetchall()

	years = dict(totals)

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None else []

	by_key = {}

	for year, key, amount in rows:
		if key is not None and amount:
			by_key.setdefault(key, {})[year] = amount

	ranked = {key: sum(values.values()) for key, values in by_key.items()}

	if by in ("kind", "award"):
		names = dict(GRANT_KINDS if by == "kind" else AWARD_TYPES)
		listed = [key for key in names if key in by_key]
	else:
		names = {key: key for key in by_key}
		listed = sorted(by_key, key=lambda key: (-ranked[key], key))[:limit]

	groups = []

	for key in listed:
		dollars = [(year, round(by_key[key].get(year, 0))) for year in span]
		groups.append(DollarGroup(key=key, name=names[key], total=sum(amount for _, amount in dollars), dollars=dollars))

	# What no listed group holds, worked out before rounding so it is 0 when every group is listed.
	other_dollars = [
		(year, max(0, round(years.get(year, 0) - sum(by_key[key].get(year, 0) for key in listed))))
		for year in span
	]

	return TermDollarsBy(
		ui=ui,
		name=row[0],
		by=by,
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		include_narrower=include_narrower,
		major_only=major_only,
		total=sum(round(years.get(year, 0)) for year in span),
		groups=groups,
		other_total=sum(amount for _, amount in other_dollars),
		other_dollars=other_dollars,
		other_groups=len(by_key) - len(groups),
	)


# Center grants, left out of every term's papers per $1M by default: one
# cancer center grant can list tens of thousands of papers.
CENTER_ACTIVITIES = ("P30", "P50")

DEFAULT_MIN_LINKED_PAPERS = 20


@dataclass(frozen=True)
class TermFunding:
	ui: str
	name: str
	tree_numbers: list[str]
	dollars: int  # traced through papers, over the fiscal years
	papers: int  # the term's papers in those years that a counted project lists
	paper_share: float  # the same papers, each counting the part of it on the term, as its dollars do


@dataclass(frozen=True)
class CancerTermDollars:
	start_year: int
	end_year: int
	include_centers: bool
	major_only: bool
	min_papers: int
	all_cancer: TermFunding  # Neoplasms: every cancer term's dollars and papers together
	terms: list[TermFunding]  # most dollars first
	excluded: int  # terms with dollars but fewer than min_papers papers


def cancer_term_dollars(
	cursor,
	*,
	start_year,
	end_year,
	include_centers=False,
	major_only=False,
	min_papers=DEFAULT_MIN_LINKED_PAPERS,
	cancer=None,
):
	"""Every cancer term's NIH dollars over fiscal years ``start_year`` to ``end_year``, and its papers.

	A term's dollars are traced through papers as in ``term_dollars``,
	narrower terms included, but summed over the years. Its papers are
	those at or below it, published in ``start_year`` to ``end_year``
	(as calendar years), that a counted project lists; ``paper_share``
	counts each of them by the part of it on the term, as its dollars do,
	so papers per dollar compare fairly across terms. Without
	``include_centers``, center grants (``CENTER_ACTIVITIES``) count for
	neither, so papers per dollar are not swamped by them. Terms are
	those under C04, as on the Landscape page's other charts; Neoplasms
	itself is ``all_cancer``. A term is listed with at least
	``min_papers`` papers.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
	"""
	if start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	if cancer is None:
		cancer = cancer_descriptors(cursor)

	years = {"start": start_year, "end": end_year}

	try:
		# Each counted project's dollars per paper over the years, and each paper's sum of them.
		cursor.execute(
			"""
			CREATE OR REPLACE TEMP TABLE paper_dollars AS
			WITH counted AS (
				SELECT core_project_num, sum(total_cost) AS dollars
				FROM reporter.projects
				WHERE subproject_id IS NULL
					AND total_cost IS NOT NULL
					AND fiscal_year BETWEEN $start AND $end
					AND (activity IS NULL OR NOT list_contains($centers, activity))
				GROUP BY core_project_num
			),
			listed AS (
				SELECT DISTINCT l.core_project_num, l.pmid
				FROM reporter.project_publications AS l
				JOIN pubmed.articles AS p ON p.pmid = l.pmid
			),
			project_papers AS (
				SELECT core_project_num, count(*) AS papers FROM listed GROUP BY core_project_num
			)
			SELECT l.pmid, sum(c.dollars / n.papers) AS dollars
			FROM listed AS l
			JOIN counted AS c USING (core_project_num)
			JOIN project_papers AS n USING (core_project_num)
			GROUP BY l.pmid
			""",
			{**years, "centers": [] if include_centers else list(CENTER_ACTIVITIES)},
		)

		# Each paper's cancer headings, each with its equal part of the paper.
		cursor.execute(
			"""
			CREATE OR REPLACE TEMP TABLE heading_weights AS
			WITH headings AS (
				SELECT DISTINCT a.pmid, a.ui
				FROM pubmed.article_mesh AS a
				JOIN (SELECT unnest($cancer) AS ui) USING (ui)
				JOIN paper_dollars USING (pmid)
				WHERE NOT $major_only OR a.major
			)
			SELECT pmid, ui, 1.0 / count(*) OVER (PARTITION BY pmid) AS weight
			FROM headings
			""",
			{"cancer": cancer, "major_only": major_only},
		)

		rows = cursor.execute(
			"""
			WITH terms AS (
				SELECT DISTINCT ui FROM mesh.tree_numbers
				WHERE tree_number = $root OR starts_with(tree_number, $root || '.')
			),
			pairs AS (
				SELECT DISTINCT t.ui AS term, n.ui AS narrower
				FROM mesh.tree_numbers AS t
				JOIN terms USING (ui)
				JOIN mesh.tree_numbers AS n
					ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
				UNION
				SELECT ui, ui FROM terms
			),
			term_papers AS (
				SELECT pairs.term, h.pmid, sum(h.weight) AS weight
				FROM heading_weights AS h
				JOIN pairs ON pairs.narrower = h.ui
				GROUP BY pairs.term, h.pmid
			)
			SELECT
				t.term,
				d.name,
				sum(t.weight * p.dollars),
				count(*) FILTER (WHERE a.year BETWEEN $start AND $end),
				coalesce(sum(t.weight) FILTER (WHERE a.year BETWEEN $start AND $end), 0)
			FROM term_papers AS t
			JOIN paper_dollars AS p USING (pmid)
			JOIN pubmed.articles AS a USING (pmid)
			JOIN mesh.descriptors AS d ON d.ui = t.term
			GROUP BY t.term, d.name
			""",
			{**years, "root": CANCER_TREE},
		).fetchall()

		tree_numbers = dict(
			cursor.execute(
				"""
				SELECT ui, list(tree_number ORDER BY tree_number)
				FROM mesh.tree_numbers
				WHERE starts_with(tree_number, $root || '.')
				GROUP BY ui
				""",
				{"root": CANCER_TREE},
			).fetchall()
		)
		root = cursor.execute(
			"SELECT ui FROM mesh.tree_numbers WHERE tree_number = $root", {"root": CANCER_TREE}
		).fetchone()
	finally:
		cursor.execute("DROP TABLE IF EXISTS heading_weights")
		cursor.execute("DROP TABLE IF EXISTS paper_dollars")

	root_ui = root[0] if root else None
	all_cancer = TermFunding(ui=root_ui or "", name="Neoplasms", tree_numbers=[CANCER_TREE], dollars=0, papers=0, paper_share=0.0)
	terms = []
	excluded = 0

	for ui, name, dollars, papers, share in rows:
		funding = TermFunding(
			ui=ui,
			name=name,
			tree_numbers=[CANCER_TREE] if ui == root_ui else tree_numbers.get(ui, []),
			dollars=round(dollars or 0),
			papers=papers,
			paper_share=round(float(share), 4),
		)

		if ui == root_ui:
			all_cancer = funding
		elif funding.dollars <= 0:
			continue
		elif papers < min_papers:
			excluded += 1
		else:
			terms.append(funding)

	terms.sort(key=lambda term: (-term.dollars, term.ui))

	return CancerTermDollars(
		start_year=start_year,
		end_year=end_year,
		include_centers=include_centers,
		major_only=major_only,
		min_papers=min_papers,
		all_cancer=all_cancer,
		terms=terms,
		excluded=excluded,
	)
