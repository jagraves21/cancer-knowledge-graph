"""A term's papers per year, broken down by its direct subterms in MeSH.

The breakdown covers the term's branch of the tree: the papers indexed
with the term or anything below one of its tree numbers. Each direct
subterm (a child in the tree) counts the papers indexed with it or with
anything below it **within that branch**. A subterm that also sits in
another branch (Lung Neoplasms is in C04 and C08) counts only its papers
under this term here, so its count can be lower than on its own.

A paper can fall in several subterms, so there are two ways to count:

- **Full counting:** a paper counts once in every subterm it falls in.
  Each subterm's count is exact, but together they add up to more than
  the term.
- **Fractional counting:** a paper in k subterms counts 1/k toward each.
  The subterms then add up exactly to the term, with "unspecified".

"Unspecified" papers are in the branch but in none of its subterms:
indexed with the term itself only. ``overlap`` says how many papers in
the subterms are in more than one.

With ``major_only`` a paper is in the branch, or in a subterm, only
through a heading that is one of its major topics.
"""

import re
from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError


# The subterms drawn one by one; the rest are grouped as "other subterms".
DEFAULT_SUBTERMS = 7
MAX_SUBTERMS = 20

# The branch whose tree number is preferred for the breadcrumb.
CANCER_TREE = "C04"


@dataclass(frozen=True)
class Named:
	ui: str
	name: str


@dataclass(frozen=True)
class YearCount:
	year: int
	papers: int
	fractional: float


@dataclass(frozen=True)
class SubtermSeries:
	ui: str | None  # None for the grouped "other subterms"
	name: str
	has_subterms: bool
	total: int
	fractional_total: float
	counts: list[YearCount]


@dataclass(frozen=True)
class Overlap:
	in_subterms: int
	in_several: int


@dataclass(frozen=True)
class Breakdown:
	term: Named
	ancestors: list[Named]
	start_year: int | None
	end_year: int | None
	major_only: bool
	subterm_count: int
	total: int
	counts: list[tuple[int, int]]
	unspecified: SubtermSeries
	subterms: list[SubtermSeries]
	other: SubtermSeries | None
	overlap: Overlap


def subterm_counts(cursor, ui, *, major_only=False, start_year=None, end_year=None, limit=DEFAULT_SUBTERMS):
	"""Papers per year for ``ui`` and each of its direct subterms.

	The ``limit`` subterms with the most papers in the range each get a
	series; the rest are grouped as one "other subterms" series. Every
	year from ``start_year`` to ``end_year`` gets a count, zeros included;
	without them the range is the first to the last year the term has a
	paper.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``, or ``limit`` is out of range.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	if not 1 <= limit <= MAX_SUBTERMS:
		raise InvalidRequestError(f"limit must be from 1 to {MAX_SUBTERMS}, not {limit}")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	term = Named(ui, row[0])
	params = {"ui": ui, "major_only": major_only, "start": start_year, "end": end_year}

	_run(cursor, _SETUP, params)

	try:
		subterms = _subterms(cursor)
		papers = dict(cursor.execute("SELECT year, count(*) FROM papers GROUP BY year").fetchall())
		unspecified = dict(
			cursor.execute(
				"SELECT p.year, count(*) FROM papers AS p ANTI JOIN hits AS h ON h.pmid = p.pmid GROUP BY p.year"
			).fetchall()
		)
		per_subterm = cursor.execute(
			"""
			SELECT h.child, h.year, count(*) AS papers, sum(1.0 / k.k) AS fractional
			FROM hits AS h
			JOIN k USING (pmid)
			GROUP BY h.child, h.year
			"""
		).fetchall()
		in_subterms, in_several = cursor.execute("SELECT count(*), count(*) FILTER (WHERE k > 1) FROM k").fetchone()

		named = sorted(subterms, key=lambda item: item[0])
		ranked = _rank(per_subterm, [child for child, _, _ in named])
		shown = ranked[:limit]
		rest = ranked[limit:]
		other_rows = []

		if rest:
			# A paper in several grouped subterms counts once in full counting.
			other_rows = cursor.execute(
				"""
				SELECT h.year, count(DISTINCT h.pmid), sum(1.0 / k.k)
				FROM hits AS h
				JOIN k USING (pmid)
				WHERE h.child IN (SELECT unnest($rest))
				GROUP BY h.year
				""",
				{"rest": rest},
			).fetchall()
	finally:
		_run(cursor, _TEARDOWN, {})

	years = list(papers)
	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None and first <= last else []

	names = {child: (name, has_children) for child, name, has_children in subterms}
	by_child = {}

	for child, year, count, fractional in per_subterm:
		by_child.setdefault(child, {})[year] = (count, float(fractional))

	series = [
		_series(child, names[child][0], names[child][1], by_child.get(child, {}), span)
		for child in shown
	]

	other = None

	if rest:
		other = _series(
			None,
			f"Other subterms ({len(rest)})",
			False,
			{year: (count, float(fractional)) for year, count, fractional in other_rows},
			span,
		)

	return Breakdown(
		term=term,
		ancestors=_ancestors(cursor, ui),
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		major_only=major_only,
		subterm_count=len(subterms),
		total=sum(papers.values()),
		counts=[(year, papers.get(year, 0)) for year in span],
		unspecified=_series(
			None,
			"Unspecified",
			False,
			{year: (count, float(count)) for year, count in unspecified.items()},
			span,
		),
		subterms=series,
		other=other,
		overlap=Overlap(in_subterms=in_subterms, in_several=in_several),
	)


# Temporary tables for one request, on the request's own cursor:
#   branch   every descriptor and tree number at or below the term's tree numbers
#   children the term's direct subterms: (child, tree_number) within the branch
#   members  child -> each descriptor at or below it within the branch
#   papers   (pmid, year) in the branch, in the year range
#   hits     (pmid, year, child): the subterms each of those papers falls in
#   k        pmid -> how many subterms it falls in
_SETUP = r"""
CREATE OR REPLACE TEMP TABLE branch AS
	SELECT DISTINCT n.ui, n.tree_number
	FROM mesh.tree_numbers AS t
	JOIN mesh.tree_numbers AS n
		ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
	WHERE t.ui = $ui;

CREATE OR REPLACE TEMP TABLE children AS
	SELECT DISTINCT n.ui AS child, n.tree_number
	FROM mesh.tree_numbers AS t
	JOIN mesh.tree_numbers AS n ON n.parent = t.tree_number
	WHERE t.ui = $ui AND n.ui <> $ui;

CREATE OR REPLACE TEMP TABLE members AS
	SELECT DISTINCT c.child, b.ui AS member
	FROM children AS c
	JOIN branch AS b
		ON b.tree_number = c.tree_number OR starts_with(b.tree_number, c.tree_number || '.');

CREATE OR REPLACE TEMP TABLE papers AS
	SELECT DISTINCT a.pmid, p.year
	FROM pubmed.article_mesh AS a
	JOIN (SELECT DISTINCT ui FROM branch) AS b ON b.ui = a.ui
	JOIN pubmed.articles AS p ON p.pmid = a.pmid
	WHERE p.year IS NOT NULL
		AND (NOT $major_only OR a.major)
		AND ($start::INTEGER IS NULL OR p.year >= $start)
		AND ($end::INTEGER IS NULL OR p.year <= $end);

CREATE OR REPLACE TEMP TABLE hits AS
	SELECT DISTINCT p.pmid, p.year, m.child
	FROM papers AS p
	JOIN pubmed.article_mesh AS a ON a.pmid = p.pmid
	JOIN members AS m ON m.member = a.ui
	WHERE NOT $major_only OR a.major;

CREATE OR REPLACE TEMP TABLE k AS
	SELECT pmid, count(*) AS k FROM hits GROUP BY pmid;
"""

_TEARDOWN = """
DROP TABLE IF EXISTS branch;
DROP TABLE IF EXISTS children;
DROP TABLE IF EXISTS members;
DROP TABLE IF EXISTS papers;
DROP TABLE IF EXISTS hits;
DROP TABLE IF EXISTS k;
"""


def _run(cursor, script, params):
	"""Run each statement of ``script`` with the parameters it names."""
	for statement in script.split(";"):
		if statement.strip():
			names = set(re.findall(r"\$(\w+)", statement))
			cursor.execute(statement, {name: value for name, value in params.items() if name in names})


def _subterms(cursor):
	"""(ui, name, has_subterms) for each direct subterm, by name."""
	return cursor.execute(
		"""
		SELECT d.ui, d.name, bool_or(EXISTS (
			SELECT 1 FROM mesh.tree_numbers AS g WHERE g.parent = c.tree_number
		)) AS has_children
		FROM children AS c
		JOIN mesh.descriptors AS d ON d.ui = c.child
		GROUP BY d.ui, d.name
		ORDER BY d.name
		"""
	).fetchall()


def _rank(per_subterm, children):
	"""Subterm UIs, most papers first (full counting), then by UI order given."""
	totals = {child: 0 for child in children}

	for child, _, count, _ in per_subterm:
		totals[child] += count

	order = {child: index for index, child in enumerate(children)}

	return sorted(children, key=lambda child: (-totals[child], order[child]))


def _series(ui, name, has_subterms, by_year, span):
	counts = [YearCount(year, *by_year.get(year, (0, 0.0))) for year in span]

	return SubtermSeries(
		ui=ui,
		name=name,
		has_subterms=has_subterms,
		total=sum(item.papers for item in counts),
		fractional_total=sum(item.fractional for item in counts),
		counts=counts,
	)


def _ancestors(cursor, ui):
	"""The descriptors above ``ui``, from the top of its tree down.

	A descriptor can sit in several places; the path follows its first
	tree number under C04 Neoplasms, or its first tree number otherwise.
	"""
	numbers = [
		number
		for (number,) in cursor.execute(
			"SELECT tree_number FROM mesh.tree_numbers WHERE ui = $ui ORDER BY tree_number", {"ui": ui}
		).fetchall()
	]

	if not numbers:
		return []

	cancer = [number for number in numbers if number == CANCER_TREE or number.startswith(CANCER_TREE + ".")]
	number = (cancer or numbers)[0]
	parts = number.split(".")
	above = [".".join(parts[:i]) for i in range(1, len(parts))]

	if not above:
		return []

	rows = cursor.execute(
		"""
		SELECT t.tree_number, d.ui, d.name
		FROM mesh.tree_numbers AS t
		JOIN mesh.descriptors AS d USING (ui)
		WHERE t.tree_number IN (SELECT unnest($above))
		""",
		{"above": above},
	).fetchall()
	by_number = {number: Named(ui, name) for number, ui, name in rows}

	return [by_number[number] for number in above if number in by_number]
