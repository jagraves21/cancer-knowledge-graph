"""PubMed counts by MeSH term, joining the ``pubmed`` and ``mesh`` stores.

Both stores are attached to one DuckDB connection (``ckg_webapp.stores``):
``pubmed.article_mesh`` (PMID, MeSH UI) and ``mesh.descriptors`` /
``mesh.tree_numbers``.

"Narrower terms" follows PubMed's own MeSH explosion: a term counts every
paper indexed with it or with any descriptor below any of its tree
numbers (Lung Neoplasms sits in C04 and C08, and both branches count).

"Major topic only" counts a paper only when the heading that matches is
marked as a major topic of the paper (``article_mesh.major``), as
PubMed's ``[majr]`` search does, so a paper that mentions a cancer only
in passing is left out.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError


STORES = ("pubmed", "mesh")

# Cancer terms are the descriptors under C04 Neoplasms.
CANCER_TREE = "C04"

MAX_TERMS = 10

# The newest years are still being indexed: many of their papers have no
# MeSH terms yet, so their counts are provisional.
PROVISIONAL_YEARS = 2


@dataclass(frozen=True)
class Term:
	ui: str
	name: str
	tree_numbers: list[str]
	papers: int


@dataclass(frozen=True)
class TermSeries:
	ui: str
	name: str
	total: int
	counts: list[tuple[int, int]]


@dataclass(frozen=True)
class YearCounts:
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	series: list[TermSeries]


def search_terms(cursor, query, limit):
	"""Cancer terms (under C04) whose name contains ``query``, case ignored.

	Names that start with ``query`` come first, then the most-studied.
	``papers`` counts papers with the term or a narrower one. An empty
	``query`` lists the most-studied cancer terms.
	"""
	pattern = f"%{_like(query.strip())}%"
	prefix = f"{_like(query.strip())}%"

	rows = cursor.execute(
		r"""
		WITH cancer AS (
			SELECT DISTINCT ui FROM mesh.tree_numbers
			WHERE tree_number = $root OR starts_with(tree_number, $root || '.')
		),
		matches AS (
			SELECT d.ui, d.name, d.name ILIKE $prefix ESCAPE '\' AS starts
			FROM mesh.descriptors AS d
			JOIN cancer USING (ui)
			WHERE d.name ILIKE $pattern ESCAPE '\'
		),
		expanded AS (
			SELECT DISTINCT m.ui AS term, n.ui AS narrower
			FROM matches AS m
			JOIN mesh.tree_numbers AS t ON t.ui = m.ui
			JOIN mesh.tree_numbers AS n
				ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
		),
		counts AS (
			SELECT e.term AS ui, count(DISTINCT a.pmid) AS papers
			FROM expanded AS e
			JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
			GROUP BY e.term
		)
		SELECT
			m.ui,
			m.name,
			(SELECT list(tree_number ORDER BY tree_number) FROM mesh.tree_numbers AS t WHERE t.ui = m.ui) AS tree_numbers,
			coalesce(c.papers, 0) AS papers
		FROM matches AS m
		LEFT JOIN counts AS c USING (ui)
		ORDER BY m.starts DESC, papers DESC, m.name
		LIMIT $limit
		""",
		{"root": CANCER_TREE, "pattern": pattern, "prefix": prefix, "limit": limit},
	).fetchall()

	return [Term(ui=ui, name=name, tree_numbers=list(trees or []), papers=papers) for ui, name, trees, papers in rows]


def publications_per_year(cursor, uis, *, include_narrower=True, major_only=False, start_year=None, end_year=None):
	"""Papers per year for each MeSH descriptor in ``uis``.

	With ``major_only`` a paper counts only when the matching heading is
	one of its major topics.

	Every year from ``start_year`` to ``end_year`` gets a count, zeros
	included. Without them the range is the first to the last year any
	of the terms has a paper. Papers without a year are left out.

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
		SELECT e.term, p.year, count(DISTINCT a.pmid) AS papers
		FROM expanded AS e
		JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
		JOIN pubmed.articles AS p ON p.pmid = a.pmid
		WHERE p.year IS NOT NULL
			AND (NOT $major_only OR a.major)
			AND ($start::INTEGER IS NULL OR p.year >= $start)
			AND ($end::INTEGER IS NULL OR p.year <= $end)
		GROUP BY e.term, p.year
		""",
		{"uis": uis, "major_only": major_only, "start": start_year, "end": end_year},
	).fetchall()

	by_term = {ui: {} for ui in uis}

	for ui, year, papers in rows:
		by_term[ui][year] = papers

	years = [year for counts in by_term.values() for year in counts]
	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)

	series = []

	for ui in uis:
		counts = by_term[ui]
		span = range(first, last + 1) if first is not None and last is not None else range(0)
		series.append(
			TermSeries(
				ui=ui,
				name=names[ui],
				# Each paper has one year, so the yearly counts add up to distinct papers.
				total=sum(counts.values()),
				counts=[(year, counts.get(year, 0)) for year in span],
			)
		)

	return YearCounts(
		start_year=first,
		end_year=last,
		include_narrower=include_narrower,
		major_only=major_only,
		series=series,
	)


@dataclass(frozen=True)
class YearTotals:
	year: int
	papers: int
	indexed_papers: int
	cancer_papers: int


@dataclass(frozen=True)
class PapersPerYear:
	start_year: int | None
	end_year: int | None
	major_only: bool
	provisional_from: int | None
	counts: list[YearTotals]


def yearly_totals(cursor, *, major_only=False):
	"""Every year's totals over the whole database, oldest first.

	With ``major_only`` the indexed and cancer papers count only major
	topics, to match a term counted the same way: ``indexed_papers`` are
	papers with at least one major topic, and ``cancer_papers`` those with
	a major cancer topic. ``papers`` is the same either way.

	- ``papers``: every paper with that year.
	- ``indexed_papers``: those indexed with at least one MeSH descriptor.
	  Shares of a term are taken of these, since a paper without MeSH
	  terms (often a recent one, not yet indexed) cannot count for any term.
	- ``cancer_papers``: those indexed with a cancer term (under C04) or
	  with anything below one of its tree numbers, the same explosion a
	  term's own count uses, so every cancer term's papers are a subset.

	The result depends only on the stores, so callers keep it
	(``Database.memo``) instead of running it per request.
	"""
	rows = cursor.execute(
		"""
		WITH cancer_terms AS (
			SELECT DISTINCT ui FROM mesh.tree_numbers
			WHERE tree_number = $root OR starts_with(tree_number, $root || '.')
		),
		cancer_descriptors AS (
			SELECT DISTINCT n.ui
			FROM mesh.tree_numbers AS t
			JOIN cancer_terms USING (ui)
			JOIN mesh.tree_numbers AS n
				ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
		),
		indexed AS (
			SELECT DISTINCT pmid FROM pubmed.article_mesh
			WHERE NOT $major_only OR major
		),
		cancer AS (
			SELECT DISTINCT a.pmid
			FROM pubmed.article_mesh AS a
			JOIN cancer_descriptors USING (ui)
			WHERE NOT $major_only OR a.major
		)
		SELECT p.year, count(*) AS papers, count(i.pmid) AS indexed_papers, count(c.pmid) AS cancer_papers
		FROM pubmed.articles AS p
		LEFT JOIN indexed AS i ON i.pmid = p.pmid
		LEFT JOIN cancer AS c ON c.pmid = p.pmid
		WHERE p.year IS NOT NULL
		GROUP BY p.year
		ORDER BY p.year
		""",
		{"root": CANCER_TREE, "major_only": major_only},
	).fetchall()

	return [YearTotals(*row) for row in rows]


def papers_per_year(totals, *, major_only=False, start_year=None, end_year=None):
	"""``totals`` (from ``yearly_totals``) for the years asked for.

	Every year from ``start_year`` to ``end_year`` gets an entry, zeros
	included. Without them the range is the first to the last year in the
	database. ``provisional_from`` is the first of the newest
	``PROVISIONAL_YEARS`` years in the database, whatever range is asked.
	``major_only`` says how ``totals`` were counted, and is passed through.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	if not totals:
		return PapersPerYear(
			start_year=start_year, end_year=end_year, major_only=major_only, provisional_from=None, counts=[]
		)

	by_year = {item.year: item for item in totals}
	newest = totals[-1].year
	first = start_year if start_year is not None else totals[0].year
	last = end_year if end_year is not None else newest

	provisional_from = newest - PROVISIONAL_YEARS + 1

	if first > last:
		# Only one end was given, and it lies beyond the data: nothing to count.
		return PapersPerYear(
			start_year=start_year,
			end_year=end_year,
			major_only=major_only,
			provisional_from=provisional_from,
			counts=[],
		)

	return PapersPerYear(
		start_year=first,
		end_year=last,
		major_only=major_only,
		provisional_from=provisional_from,
		counts=[by_year.get(year, YearTotals(year, 0, 0, 0)) for year in range(first, last + 1)],
	)


def narrower_terms_sql(include_narrower):
	"""SQL for (term, narrower) pairs: each UI in ``$uis`` and what it counts.

	With ``include_narrower`` a term counts every descriptor at or below
	any of its tree numbers, as PubMed's MeSH explosion does; without it,
	only itself.
	"""
	if not include_narrower:
		return "SELECT unnest($uis) AS term, unnest($uis) AS narrower"

	return """
		SELECT DISTINCT t.ui AS term, n.ui AS narrower
		FROM mesh.tree_numbers AS t
		JOIN mesh.tree_numbers AS n
			ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
		WHERE t.ui IN (SELECT unnest($uis))
		UNION
		SELECT unnest($uis) AS term, unnest($uis) AS narrower
	"""


def _like(text):
	r"""Escape ``%``, ``_`` and ``\`` for a LIKE pattern with ``ESCAPE '\'``."""
	return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
