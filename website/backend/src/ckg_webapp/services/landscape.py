"""Every cancer term at once: which are rising and which are falling.

``term_year_counts`` counts, for every descriptor under C04 Neoplasms,
its papers per year, with narrower terms (the same MeSH explosion a
term's count uses on the Trends page). It is the first query over all
cancer terms together, and depends only on the stores, so callers keep
it (``Database.memo``) and ``term_growth`` sums its years into any two
periods without querying again.

``term_growth`` compares two periods for every term with enough papers:

- ``growth``: the change in the term's average papers a year, recent
  against earlier. It includes PubMed's own growth.
- ``share_growth``: the change in the term's share of cancer papers.
  A term that only keeps pace with cancer research as a whole is at 0,
  so this is the measure of a term gaining or losing ground.
"""

from dataclasses import dataclass

from ..exceptions import InvalidRequestError
from .pubmed import CANCER_TREE, PROVISIONAL_YEARS


# Years in each default period.
PERIOD_YEARS = 5

DEFAULT_MIN_PAPERS = 100


@dataclass(frozen=True)
class TermYears:
	ui: str
	name: str
	tree_numbers: list[str]  # under C04, where the term sits in the cancer tree
	counts: dict[int, int]


@dataclass(frozen=True)
class Period:
	start_year: int
	end_year: int
	papers: int

	@property
	def years(self):
		return self.end_year - self.start_year + 1

	@property
	def per_year(self):
		return self.papers / self.years


@dataclass(frozen=True)
class TermGrowth:
	ui: str
	name: str
	tree_numbers: list[str]
	earlier: Period
	recent: Period
	growth: float
	share_growth: float


@dataclass(frozen=True)
class Landscape:
	earlier: Period  # all cancer papers in the earlier period
	recent: Period  # all cancer papers in the recent period
	growth: float  # of all cancer papers
	major_only: bool
	min_papers: int
	provisional_from: int | None
	excluded: int  # terms left out for too few papers
	terms: list[TermGrowth]


def term_year_counts(cursor, *, major_only=False):
	"""Papers per year for every cancer term (under C04), narrower terms included.

	The top of the tree, Neoplasms itself, is left out: its papers are
	all cancer papers, the baseline every term is compared with.
	"""
	rows = cursor.execute(
		"""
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
		),
		papers AS (
			SELECT DISTINCT pairs.term, a.pmid, p.year
			FROM pubmed.article_mesh AS a
			JOIN pairs ON pairs.narrower = a.ui
			JOIN pubmed.articles AS p ON p.pmid = a.pmid
			WHERE p.year IS NOT NULL
				AND (NOT $major_only OR a.major)
		)
		SELECT papers.term, d.name, papers.year, count(*)
		FROM papers
		JOIN mesh.descriptors AS d ON d.ui = papers.term
		GROUP BY papers.term, d.name, papers.year
		""",
		{"root": CANCER_TREE, "major_only": major_only},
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

	terms = {}

	for ui, name, year, papers in rows:
		terms.setdefault(ui, TermYears(ui=ui, name=name, tree_numbers=tree_numbers.get(ui, []), counts={})).counts[year] = papers

	return sorted(terms.values(), key=lambda term: term.ui)


def default_periods(newest_year):
	"""The newest ``PERIOD_YEARS`` settled years, and the ``PERIOD_YEARS`` before.

	Settled years are those before the provisional ones.
	"""
	last = newest_year - PROVISIONAL_YEARS

	return (last - 2 * PERIOD_YEARS + 1, last - PERIOD_YEARS), (last - PERIOD_YEARS + 1, last)


def term_growth(terms, totals, *, earlier=None, recent=None, major_only=False, min_papers=DEFAULT_MIN_PAPERS):
	"""Every term's growth from ``earlier`` to ``recent``, fastest first.

	``terms`` comes from ``term_year_counts`` and ``totals`` from
	``pubmed.yearly_totals``, both counted with the same ``major_only``.
	``earlier`` and ``recent`` are (first year, last year); without them,
	``default_periods``. A term is listed only with papers in both periods
	and at least ``min_papers`` in the two together.

	Raises:
		InvalidRequestError: a period ends before it starts, or the
			periods hold no cancer papers to compare with.
	"""
	newest = totals[-1].year if totals else None
	provisional_from = newest - PROVISIONAL_YEARS + 1 if newest is not None else None

	if earlier is None or recent is None:
		if newest is None:
			raise InvalidRequestError("There are no papers to compare")

		defaults = default_periods(newest)
		earlier = earlier or defaults[0]
		recent = recent or defaults[1]

	for name, (start, end) in (("earlier", earlier), ("recent", recent)):
		if start > end:
			raise InvalidRequestError(f"The {name} period starts after it ends: {start}-{end}")

	def period(counts, span):
		start, end = span
		return Period(start, end, sum(papers for year, papers in counts.items() if start <= year <= end))

	cancer_counts = {item.year: item.cancer_papers for item in totals}
	cancer_earlier = period(cancer_counts, earlier)
	cancer_recent = period(cancer_counts, recent)

	if not cancer_earlier.papers or not cancer_recent.papers:
		raise InvalidRequestError(f"No cancer papers in {earlier[0]}-{earlier[1]} or {recent[0]}-{recent[1]} to compare")

	cancer_ratio = cancer_recent.per_year / cancer_earlier.per_year
	growths = []
	excluded = 0

	for term in terms:
		term_earlier = period(term.counts, earlier)
		term_recent = period(term.counts, recent)

		if not term_earlier.papers and not term_recent.papers:
			continue

		if not term_earlier.papers or not term_recent.papers or term_earlier.papers + term_recent.papers < min_papers:
			excluded += 1
			continue

		ratio = term_recent.per_year / term_earlier.per_year

		growths.append(
			TermGrowth(
				ui=term.ui,
				name=term.name,
				tree_numbers=term.tree_numbers,
				earlier=term_earlier,
				recent=term_recent,
				growth=ratio - 1,
				share_growth=ratio / cancer_ratio - 1,
			)
		)

	growths.sort(key=lambda item: (-item.share_growth, item.ui))

	return Landscape(
		earlier=cancer_earlier,
		recent=cancer_recent,
		growth=cancer_ratio - 1,
		major_only=major_only,
		min_papers=min_papers,
		provisional_from=provisional_from,
		excluded=excluded,
		terms=growths,
	)
