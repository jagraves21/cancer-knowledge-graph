"""The drugs and techniques studied with a term: its co-topics.

A co-topic is a MeSH descriptor indexed on the same paper as the term,
from one branch of the tree:

- ``D``: Chemicals and Drugs, such as Cisplatin or Antibodies, Monoclonal.
- ``E``: Analytical, Diagnostic and Therapeutic Techniques, and Equipment,
  such as Radiotherapy or Positron-Emission Tomography.

The term is matched as everywhere else (narrower terms included unless
asked not to, major topics only when asked). A co-topic counts on any of
the paper's headings, as indexed: it is not rolled up to broader
descriptors, so Cisplatin and Platinum Compounds count separately.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import narrower_terms_sql


BRANCHES = {
	"D": "Chemicals and Drugs",
	"E": "Analytical, Diagnostic and Therapeutic Techniques, and Equipment",
}

DEFAULT_TOPICS = 20
MAX_TOPICS = 50


@dataclass(frozen=True)
class TopicSeries:
	ui: str
	name: str
	total: int
	counts: list[tuple[int, int]]


@dataclass(frozen=True)
class CoTopics:
	ui: str
	name: str
	branch: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	total: int
	counts: list[tuple[int, int]]
	with_topic: int  # term papers with at least one co-topic from the branch
	topics: list[TopicSeries]


def co_topics(
	cursor,
	ui,
	*,
	branch="D",
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_TOPICS,
):
	"""The ``limit`` co-topics from ``branch`` on the most of ``ui``'s papers, per year.

	Every year from ``start_year`` to ``end_year`` gets a count, zeros
	included; without them the range is the first to the last year the
	term has a paper. Topics come with the most papers first.

	Raises:
		InvalidRequestError: an unknown branch, or ``start_year`` after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if branch not in BRANCHES:
		raise InvalidRequestError(f"Not a co-topic branch: {branch!r}")

	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	params = {
		"uis": [ui],
		"major_only": major_only,
		"start": start_year,
		"end": end_year,
		"branch": branch,
		"limit": limit,
	}

	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE co_papers AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT DISTINCT a.pmid, p.year
		FROM expanded AS e
		JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
		JOIN pubmed.articles AS p ON p.pmid = a.pmid
		WHERE p.year IS NOT NULL
			AND (NOT $major_only OR a.major)
			AND ($start::INTEGER IS NULL OR p.year >= $start)
			AND ($end::INTEGER IS NULL OR p.year <= $end)
		""",
		{key: params[key] for key in ("uis", "major_only", "start", "end")},
	)

	try:
		years = dict(cursor.execute("SELECT year, count(*) FROM co_papers GROUP BY year").fetchall())

		cursor.execute(
			"""
			CREATE OR REPLACE TEMP TABLE co_hits AS
			SELECT DISTINCT c.pmid, c.year, a.ui
			FROM co_papers AS c
			JOIN pubmed.article_mesh AS a ON a.pmid = c.pmid
			WHERE a.ui IN (
				SELECT ui FROM mesh.tree_numbers WHERE starts_with(tree_number, $branch)
			)
			""",
			{"branch": branch},
		)

		with_topic = cursor.execute("SELECT count(DISTINCT pmid) FROM co_hits").fetchone()[0]

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT h.ui, d.name, count(*) AS total
				FROM co_hits AS h
				JOIN mesh.descriptors AS d ON d.ui = h.ui
				GROUP BY h.ui, d.name
				ORDER BY total DESC, d.name
				LIMIT $limit
			)
			SELECT top.ui, top.name, top.total, h.year, count(*)
			FROM top
			JOIN co_hits AS h ON h.ui = top.ui
			GROUP BY top.ui, top.name, top.total, h.year
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS co_hits")
		cursor.execute("DROP TABLE IF EXISTS co_papers")

	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None and first <= last else []

	topics = {}

	for topic_ui, name, total, year, papers in rows:
		topics.setdefault(topic_ui, (name, total, {}))[2][year] = papers

	series = [
		TopicSeries(ui=topic_ui, name=name, total=total, counts=[(year, by_year.get(year, 0)) for year in span])
		for topic_ui, (name, total, by_year) in topics.items()
	]
	series.sort(key=lambda item: (-item.total, item.name))

	counts = [(year, years.get(year, 0)) for year in span]

	return CoTopics(
		ui=ui,
		name=row[0],
		branch=branch,
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		include_narrower=include_narrower,
		major_only=major_only,
		total=sum(papers for _, papers in counts),
		counts=counts,
		with_topic=with_topic,
		topics=series,
	)
