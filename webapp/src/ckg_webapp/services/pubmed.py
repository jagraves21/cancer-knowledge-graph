"""PubMed counts by MeSH term, joining the ``pubmed`` and ``mesh`` stores.

Both stores are attached to one DuckDB connection (``ckg_webapp.stores``):
``pubmed.article_mesh`` (PMID, MeSH UI) from ckg_pubmed's make_db.py and
``mesh.descriptors`` / ``mesh.tree_numbers`` from ckg_mesh's.

"Narrower terms" follows PubMed's own MeSH explosion: a term counts every
paper indexed with it or with any descriptor below any of its tree
numbers (Lung Neoplasms sits in C04 and C08, and both branches count).
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError


STORES = ("pubmed", "mesh")

# Cancer terms are the descriptors under C04 Neoplasms.
CANCER_TREE = "C04"

MAX_TERMS = 10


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
	sample_rate: float | None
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


def publications_per_year(cursor, uis, *, include_narrower=True, start_year=None, end_year=None):
	"""Papers per year for each MeSH descriptor in ``uis``.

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

	if include_narrower:
		expanded = """
			SELECT DISTINCT t.ui AS term, n.ui AS narrower
			FROM mesh.tree_numbers AS t
			JOIN mesh.tree_numbers AS n
				ON n.tree_number = t.tree_number OR starts_with(n.tree_number, t.tree_number || '.')
			WHERE t.ui IN (SELECT unnest($uis))
			UNION
			SELECT unnest($uis) AS term, unnest($uis) AS narrower
		"""
	else:
		expanded = "SELECT unnest($uis) AS term, unnest($uis) AS narrower"

	rows = cursor.execute(
		f"""
		WITH expanded AS ({expanded})
		SELECT e.term, p.year, count(DISTINCT a.pmid) AS papers
		FROM expanded AS e
		JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
		JOIN pubmed.articles AS p ON p.pmid = a.pmid
		WHERE p.year IS NOT NULL
			AND ($start::INTEGER IS NULL OR p.year >= $start)
			AND ($end::INTEGER IS NULL OR p.year <= $end)
		GROUP BY e.term, p.year
		""",
		{"uis": uis, "start": start_year, "end": end_year},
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
		sample_rate=_sample_rate(cursor),
		series=series,
	)


def _sample_rate(cursor):
	try:
		row = cursor.execute("SELECT sample_rate FROM pubmed.database_info LIMIT 1").fetchone()
	except Exception:
		return None

	return row[0] if row else None


def _like(text):
	r"""Escape ``%``, ``_`` and ``\`` for a LIKE pattern with ``ESCAPE '\'``."""
	return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
