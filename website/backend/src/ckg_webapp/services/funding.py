"""Who funds a term's research: the grants its papers list, per year.

PubMed records the grants a paper acknowledges (``articles.grants``:
id, acronym, agency, and country). This counts, per year, the term's
papers that list any grant, and its papers by funder: by agency (such as
"NCI NIH HHS") or by the agency's country.

A paper that lists several funders counts once for each, so funders add
up to more than the papers with a grant. A funder counts a paper once,
however many of its grants the paper lists.

PubMed's grant lists are far from complete: NIH grants have been recorded
systematically for decades, while most other funders only appear when a
journal deposits them. So the share with a grant is a lower bound, and
the funders are not a fair comparison of who pays for what.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import narrower_terms_sql


GROUPINGS = ("agency", "country")

DEFAULT_FUNDERS = 8
MAX_FUNDERS = 20


@dataclass(frozen=True)
class FunderSeries:
	name: str
	total: int
	counts: list[tuple[int, int]]


@dataclass(frozen=True)
class Funding:
	ui: str
	name: str
	by: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	total: int
	with_grant: int
	counts: list[tuple[int, int, int]]  # year, papers, papers with a grant
	funders: list[FunderSeries]
	other_funders: int  # funders not listed


def funding(
	cursor,
	ui,
	*,
	by="agency",
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_FUNDERS,
):
	"""The term's papers with a grant per year, and the ``limit`` funders on the most papers.

	Every year from ``start_year`` to ``end_year`` gets a count, zeros
	included; without them the range is the first to the last year the
	term has a paper. Funders come with the most papers first.

	Raises:
		InvalidRequestError: an unknown grouping, or ``start_year`` after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if by not in GROUPINGS:
		raise InvalidRequestError(f"Not a funder grouping: {by!r}")

	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE funded_papers AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)}),
		matched AS (
			SELECT DISTINCT a.pmid
			FROM expanded AS e
			JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
			WHERE NOT $major_only OR a.major
		)
		SELECT p.pmid, p.year, p.grants
		FROM matched
		JOIN pubmed.articles AS p ON p.pmid = matched.pmid
		WHERE p.year IS NOT NULL
			AND ($start::INTEGER IS NULL OR p.year >= $start)
			AND ($end::INTEGER IS NULL OR p.year <= $end)
		""",
		{"uis": [ui], "major_only": major_only, "start": start_year, "end": end_year},
	)

	try:
		years = {
			year: (papers, with_grant)
			for year, papers, with_grant in cursor.execute(
				"""
				SELECT year, count(*), count(*) FILTER (WHERE len(grants) > 0)
				FROM funded_papers
				GROUP BY year
				"""
			).fetchall()
		}

		# The field is chosen from GROUPINGS above, never from the request as typed.
		cursor.execute(
			f"""
			CREATE OR REPLACE TEMP TABLE funder_hits AS
			SELECT DISTINCT pmid, year, name
			FROM (
				SELECT pmid, year, trim(grant_item.{by}) AS name
				FROM (SELECT pmid, year, unnest(grants) AS grant_item FROM funded_papers)
			)
			WHERE name IS NOT NULL AND name <> ''
			"""
		)

		funder_count = cursor.execute("SELECT count(DISTINCT name) FROM funder_hits").fetchone()[0]

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT name, count(*) AS total
				FROM funder_hits
				GROUP BY name
				ORDER BY total DESC, name
				LIMIT $limit
			)
			SELECT top.name, top.total, h.year, count(*)
			FROM top
			JOIN funder_hits AS h ON h.name = top.name
			GROUP BY top.name, top.total, h.year
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS funder_hits")
		cursor.execute("DROP TABLE IF EXISTS funded_papers")

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None and first <= last else []

	funders = {}

	for name, total, year, papers in rows:
		funders.setdefault(name, (total, {}))[1][year] = papers

	series = [
		FunderSeries(name=name, total=total, counts=[(year, by_year.get(year, 0)) for year in span])
		for name, (total, by_year) in funders.items()
	]
	series.sort(key=lambda item: (-item.total, item.name))

	counts = [(year, *years.get(year, (0, 0))) for year in span]

	return Funding(
		ui=ui,
		name=row[0],
		by=by,
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		include_narrower=include_narrower,
		major_only=major_only,
		total=sum(papers for _, papers, _ in counts),
		with_grant=sum(with_grant for _, _, with_grant in counts),
		counts=counts,
		funders=series,
		other_funders=funder_count - len(series),
	)
