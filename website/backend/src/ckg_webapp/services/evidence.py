"""A term's papers per year by kind of research: the evidence pipeline.

PubMed tags each paper with MeSH publication types, such as Case Reports,
Clinical Trial, Phase III, or Meta-Analysis. They are grouped here into a
fixed set, from early, small evidence to trials and pooled analyses.

A paper can carry several types (a Randomized Controlled Trial that is
also a Clinical Trial, Phase III). Each paper counts once, in the first
group of ``GROUPS`` it belongs to: the strongest evidence first. So the
groups never overlap and add up to the term's papers, with ``other`` for
papers with none of these types.

Groups are defined by publication type **names**, and the UIs come from
the MeSH store at query time, so the join to ``articles.publication_types``
is still on native UIs, without UIs hard-coded here.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError, NotFoundError
from .pubmed import narrower_terms_sql


@dataclass(frozen=True)
class Group:
	id: str
	name: str
	types: tuple[str, ...]


# In order of priority: a paper counts in the first group it belongs to.
GROUPS = (
	Group("meta-analyses", "Meta-Analyses and Systematic Reviews", ("Meta-Analysis", "Network Meta-Analysis", "Systematic Review")),
	Group("phase-4", "Phase IV Trials", ("Clinical Trial, Phase IV",)),
	Group("phase-3", "Phase III Trials", ("Clinical Trial, Phase III",)),
	Group("phase-2", "Phase II Trials", ("Clinical Trial, Phase II",)),
	Group("phase-1", "Phase I Trials", ("Clinical Trial, Phase I",)),
	Group("randomized", "Other Randomized Controlled Trials", ("Randomized Controlled Trial", "Equivalence Trial")),
	Group(
		"other-trials",
		"Other Clinical Trials",
		("Clinical Trial", "Controlled Clinical Trial", "Pragmatic Clinical Trial", "Adaptive Clinical Trial"),
	),
	Group("reviews", "Reviews", ("Review", "Scoping Review")),
	Group("case-reports", "Case Reports", ("Case Reports",)),
)

OTHER = Group("other", "Other Papers", ())


@dataclass(frozen=True)
class GroupSeries:
	id: str
	name: str
	types: list[str]
	total: int
	counts: list[tuple[int, int]]


@dataclass(frozen=True)
class EvidencePipeline:
	ui: str
	name: str
	start_year: int | None
	end_year: int | None
	include_narrower: bool
	major_only: bool
	total: int
	counts: list[tuple[int, int]]
	groups: list[GroupSeries]


def publication_types_per_year(cursor, ui, *, include_narrower=True, major_only=False, start_year=None, end_year=None):
	"""Papers per year for ``ui``, split into the ``GROUPS`` and ``OTHER``.

	Every year from ``start_year`` to ``end_year`` gets a count, zeros
	included; without them the range is the first to the last year the
	term has a paper.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	if start_year is not None and end_year is not None and start_year > end_year:
		raise InvalidRequestError(f"start_year ({start_year}) is after end_year ({end_year})")

	row = cursor.execute("SELECT name FROM mesh.descriptors WHERE ui = $ui", {"ui": ui}).fetchone()

	if row is None:
		raise NotFoundError(f"Not a MeSH descriptor: {ui}")

	groups = [(rank, group.id, type_name) for rank, group in enumerate(GROUPS) for type_name in group.types]

	rows = cursor.execute(
		f"""
		WITH expanded AS ({narrower_terms_sql(include_narrower)}),
		papers AS (
			SELECT DISTINCT a.pmid, p.year, p.publication_types
			FROM expanded AS e
			JOIN pubmed.article_mesh AS a ON a.ui = e.narrower
			JOIN pubmed.articles AS p ON p.pmid = a.pmid
			WHERE p.year IS NOT NULL
				AND (NOT $major_only OR a.major)
				AND ($start::INTEGER IS NULL OR p.year >= $start)
				AND ($end::INTEGER IS NULL OR p.year <= $end)
		),
		groups AS (
			SELECT g.rank, g.id, d.ui
			FROM (SELECT unnest($ranks) AS rank, unnest($ids) AS id, unnest($names) AS name) AS g
			JOIN mesh.descriptors AS d ON d.name = g.name
		),
		ranked AS (
			SELECT p.pmid, p.year, min(g.rank) AS rank
			FROM papers AS p
			LEFT JOIN (SELECT pmid, unnest(publication_types) AS ui FROM papers) AS t ON t.pmid = p.pmid
			LEFT JOIN groups AS g ON g.ui = t.ui
			GROUP BY p.pmid, p.year
		)
		SELECT year, rank, count(*) FROM ranked GROUP BY year, rank
		""",
		{
			"uis": [ui],
			"major_only": major_only,
			"start": start_year,
			"end": end_year,
			"ranks": [rank for rank, _, _ in groups],
			"ids": [group_id for _, group_id, _ in groups],
			"names": [name for _, _, name in groups],
		},
	).fetchall()

	by_rank = {}
	totals = {}

	for year, rank, papers in rows:
		key = len(GROUPS) if rank is None else rank
		by_rank.setdefault(key, {})[year] = papers
		totals[year] = totals.get(year, 0) + papers

	years = list(totals)
	first = start_year if start_year is not None else (min(years) if years else None)
	last = end_year if end_year is not None else (max(years) if years else None)
	span = list(range(first, last + 1)) if first is not None and last is not None and first <= last else []

	series = []

	for rank, group in enumerate((*GROUPS, OTHER)):
		counts = [(year, by_rank.get(rank, {}).get(year, 0)) for year in span]
		series.append(
			GroupSeries(
				id=group.id,
				name=group.name,
				types=list(group.types),
				total=sum(papers for _, papers in counts),
				counts=counts,
			)
		)

	counts = [(year, totals.get(year, 0)) for year in span]

	return EvidencePipeline(
		ui=ui,
		name=row[0],
		start_year=span[0] if span else start_year,
		end_year=span[-1] if span else end_year,
		include_narrower=include_narrower,
		major_only=major_only,
		total=sum(papers for _, papers in counts),
		counts=counts,
		groups=series,
	)
