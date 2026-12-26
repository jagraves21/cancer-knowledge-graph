"""The genes tied to a cancer term, from the PubTator3, PubMed, and MeSH stores.

PubTator3 reads the title and abstract of each paper and says which gene
it ties to which disease. A paper counts for a gene and a term when:

- it is the term's paper, matched by its MeSH terms as everywhere else; and
- PubTator3 ties the gene to the term in it, or with narrower terms to one
  at or below it. The gene of another disease in the paper does not count.

Only papers in the PubMed store count, so the shares hold when it is a
sample. Only human genes count, since the store names no others.
"""

from dataclasses import dataclass

from ..exceptions import NotFoundError
from .pubmed import narrower_terms_sql
from .trials import check_years, term_name


STORES = ("pubtator3", "pubmed", "mesh")

DEFAULT_GENES = 20
MAX_GENES = 50

DEFAULT_PAPERS = 25
MAX_PAPERS = 100


@dataclass(frozen=True)
class GeneSeries:
	gene_id: str
	symbol: str
	name: str
	total: int
	counts: list[tuple[int, int]]  # (year, papers), zeros included


@dataclass(frozen=True)
class TermGenes:
	ui: str
	name: str
	include_narrower: bool
	major_only: bool
	start_year: int | None
	end_year: int | None
	total: int  # the term's papers
	counts: list[tuple[int, int]]
	with_gene: int  # of those, the ones that tie a gene to the term
	all_genes: int  # different genes in them
	genes: list[GeneSeries]  # most papers first


@dataclass(frozen=True)
class GenePaper:
	pmid: int
	year: int
	journal: str | None
	cancers: list[tuple[str, str]]  # (ui, name) of what the gene is tied to, at or below the term


@dataclass(frozen=True)
class GenePapers:
	ui: str
	name: str
	gene_id: str
	symbol: str
	gene_name: str
	include_narrower: bool
	major_only: bool
	start_year: int | None
	end_year: int | None
	total: int
	offset: int
	papers: list[GenePaper]  # newest first


def term_genes(
	cursor,
	ui,
	*,
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_GENES,
):
	"""The ``limit`` genes tied to the term in the most of its papers, per year.

	Every year from ``start_year`` to ``end_year`` gets a count, zeros
	included; without them the range is the first to the last year the
	term has a paper.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor.
	"""
	check_years(start_year, end_year)
	name = term_name(cursor, ui)

	_term_papers(cursor, ui, include_narrower, major_only, start_year, end_year)

	try:
		years = dict(cursor.execute("SELECT year, count(*) FROM gene_term_papers GROUP BY year").fetchall())

		cursor.execute(
			f"""
			CREATE OR REPLACE TEMP TABLE gene_hits AS
			WITH expanded AS ({narrower_terms_sql(include_narrower)})
			SELECT DISTINCT p.pmid, p.year, g.gene_id, g.symbol, g.name
			FROM pubtator3.relations AS r
			JOIN gene_term_papers AS p USING (pmid)
			JOIN pubtator3.genes AS g ON g.gene_id = r.b_id
			WHERE r.a_type = 'Disease' AND r.b_type = 'Gene'
				AND r.a_id IN (SELECT narrower FROM expanded)
			""",
			{"uis": [ui]},
		)

		with_gene, all_genes = cursor.execute("SELECT count(DISTINCT pmid), count(DISTINCT gene_id) FROM gene_hits").fetchone()

		rows = cursor.execute(
			"""
			WITH top AS (
				SELECT gene_id, symbol, name, count(*) AS total
				FROM gene_hits
				GROUP BY ALL
				ORDER BY total DESC, symbol, gene_id
				LIMIT $limit
			)
			SELECT top.gene_id, top.symbol, top.name, top.total, h.year, count(*)
			FROM top
			JOIN gene_hits AS h USING (gene_id)
			GROUP BY ALL
			ORDER BY top.total DESC, top.symbol, top.gene_id
			""",
			{"limit": limit},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS gene_hits")
		cursor.execute("DROP TABLE IF EXISTS gene_term_papers")

	first = start_year if start_year is not None else min(years, default=None)
	last = end_year if end_year is not None else max(years, default=None)
	span = [] if first is None or last is None else list(range(first, last + 1))
	genes = {}

	for gene_id, symbol, gene_name, total, year, papers in rows:
		genes.setdefault(gene_id, (symbol, gene_name, total, {}))[3][year] = papers

	return TermGenes(
		ui=ui,
		name=name,
		include_narrower=include_narrower,
		major_only=major_only,
		start_year=first,
		end_year=last,
		total=sum(years.values()),
		counts=[(year, years.get(year, 0)) for year in span],
		with_gene=with_gene,
		all_genes=all_genes,
		genes=[
			GeneSeries(
				gene_id=gene_id,
				symbol=symbol,
				name=gene_name,
				total=total,
				counts=[(year, by_year.get(year, 0)) for year in span],
			)
			for gene_id, (symbol, gene_name, total, by_year) in genes.items()
		],
	)


def gene_papers(
	cursor,
	ui,
	gene_id,
	*,
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	limit=DEFAULT_PAPERS,
	offset=0,
):
	"""The papers ``term_genes`` counts for one gene, newest first, ``limit`` from ``offset``.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor, or ``gene_id`` not a human gene.
	"""
	check_years(start_year, end_year)
	name = term_name(cursor, ui)
	gene = cursor.execute("SELECT symbol, name FROM pubtator3.genes WHERE gene_id = $gene", {"gene": gene_id}).fetchone()

	if gene is None:
		raise NotFoundError(f"Not a human gene: {gene_id}")

	_term_papers(cursor, ui, include_narrower, major_only, start_year, end_year)

	try:
		rows = cursor.execute(
			f"""
			WITH expanded AS ({narrower_terms_sql(include_narrower)})
			SELECT p.pmid, p.year, p.journal,
				list(DISTINCT {{'ui': d.ui, 'name': d.name}}) AS cancers
			FROM pubtator3.relations AS r
			JOIN gene_term_papers AS p USING (pmid)
			JOIN mesh.descriptors AS d ON d.ui = r.a_id
			WHERE r.a_type = 'Disease' AND r.b_type = 'Gene' AND r.b_id = $gene
				AND r.a_id IN (SELECT narrower FROM expanded)
			GROUP BY p.pmid, p.year, p.journal
			ORDER BY p.year DESC, p.pmid DESC
			""",
			{"uis": [ui], "gene": gene_id},
		).fetchall()
	finally:
		cursor.execute("DROP TABLE IF EXISTS gene_term_papers")

	return GenePapers(
		ui=ui,
		name=name,
		gene_id=gene_id,
		symbol=gene[0],
		gene_name=gene[1],
		include_narrower=include_narrower,
		major_only=major_only,
		start_year=start_year,
		end_year=end_year,
		total=len(rows),
		offset=offset,
		papers=[
			GenePaper(
				pmid=pmid,
				year=year,
				journal=journal,
				cancers=sorted(((item["ui"], item["name"]) for item in cancers), key=lambda item: item[1]),
			)
			for pmid, year, journal, cancers in rows[offset : offset + limit]
		],
	)


def _term_papers(cursor, ui, include_narrower, major_only, start_year, end_year):
	"""The term's papers with a year, as the temporary table ``gene_term_papers``."""
	cursor.execute(
		f"""
		CREATE OR REPLACE TEMP TABLE gene_term_papers AS
		WITH expanded AS ({narrower_terms_sql(include_narrower)})
		SELECT p.pmid, p.year, p.journal
		FROM pubmed.articles AS p
		WHERE p.year IS NOT NULL
			AND ($start::INTEGER IS NULL OR p.year >= $start)
			AND ($end::INTEGER IS NULL OR p.year <= $end)
			AND p.pmid IN (
				SELECT a.pmid
				FROM pubmed.article_mesh AS a
				JOIN expanded AS e ON e.narrower = a.ui
				WHERE NOT $major_only OR a.major
			)
		""",
		{"uis": [ui], "major_only": major_only, "start": start_year, "end": end_year},
	)
