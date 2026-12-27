"""The genes tied to a cancer term, from the PubTator3, PubMed, and MeSH stores.

PubTator3 reads the title and abstract of each paper and says which gene
it ties to which disease. A paper counts for a gene and a term when:

- it is the term's paper, matched by its MeSH terms as everywhere else; and
- PubTator3 ties the gene to the term in it, or with narrower terms to one
  at or below it. The gene of another disease in the paper does not count.

Only papers in the PubMed store count, so the shares hold when it is a
sample. Only human genes count, since the store names no others.

A gene's NIH dollars (``gene_dollars``) are traced through the same papers.
Each fiscal year of a project's dollars is shared equally among the papers
it published from that year through ``DOLLAR_YEARS`` years later. A paper's
share goes to its cancer terms equally, as in ``reporter.term_dollars``, and
the term's part of it then to the genes tied to the term, equally. A term's
own dollars are shared among a project's papers of any year instead: a
project rarely changes cancers, but one that runs for decades moves to new
genes, which would get dollars from before they were known.
"""

from dataclasses import dataclass

from ..exceptions import NotFoundError
from .pubmed import narrower_terms_sql
from .reporter import cancer_descriptors, make_term_weights
from .trials import check_years, term_name


STORES = ("pubtator3", "pubmed", "mesh")

DOLLAR_STORES = (*STORES, "reporter")

DEFAULT_GENES = 20
MAX_GENES = 50

DEFAULT_PAPERS = 25
MAX_PAPERS = 100

DOLLAR_YEARS = 3

# With fewer papers that got NIH dollars than this, one grant can make up a gene's dollars.
MIN_DOLLAR_PAPERS = 10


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


@dataclass(frozen=True)
class TopProject:
	core_project_num: str
	title: str | None
	share: float  # of the gene's dollars


@dataclass(frozen=True)
class GeneDollars:
	gene_id: str
	symbol: str
	name: str
	papers: int  # that tie the gene to the term and got dollars, whatever the fiscal year
	total: int | None  # None with fewer than MIN_DOLLAR_PAPERS papers, as are the rest
	dollars: list[tuple[int, int]] | None  # (fiscal year, dollars), zeros included
	top_project: TopProject | None  # the one with the most of the gene's dollars


@dataclass(frozen=True)
class TermGeneDollars:
	ui: str
	name: str
	include_narrower: bool
	major_only: bool
	start_year: int | None  # the fiscal years in the RePORTER store that were asked for
	end_year: int | None
	genes: list[GeneDollars]  # in the order asked for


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


def gene_dollars(
	cursor,
	ui,
	gene_ids,
	*,
	include_narrower=True,
	major_only=False,
	start_year=None,
	end_year=None,
	cancer=None,
):
	"""NIH's dollars for each of some genes in a cancer term, per fiscal year.

	The rule is at the top of this module. ``cancer`` is
	``reporter.cancer_descriptors``, worked out here when not given.

	Raises:
		InvalidRequestError: ``start_year`` is after ``end_year``.
		NotFoundError: ``ui`` is not a MeSH descriptor, or one of ``gene_ids`` not a human gene.
	"""
	check_years(start_year, end_year)
	name = term_name(cursor, ui)
	gene_ids = list(dict.fromkeys(gene_ids))
	known = {
		gene_id: (symbol, gene_name)
		for gene_id, symbol, gene_name in cursor.execute(
			"SELECT gene_id, symbol, name FROM pubtator3.genes WHERE gene_id IN (SELECT unnest($genes))", {"genes": gene_ids}
		).fetchall()
	}

	for gene_id in gene_ids:
		if gene_id not in known:
			raise NotFoundError(f"Not a human gene: {gene_id}")

	years = [
		year
		for (year,) in cursor.execute(
			"""
			SELECT DISTINCT fiscal_year
			FROM reporter.projects
			WHERE fiscal_year IS NOT NULL
				AND ($start::INTEGER IS NULL OR fiscal_year >= $start)
				AND ($end::INTEGER IS NULL OR fiscal_year <= $end)
			ORDER BY fiscal_year
			""",
			{"start": start_year, "end": end_year},
		).fetchall()
	]

	if cancer is None:
		cancer = cancer_descriptors(cursor)

	try:
		make_term_weights(cursor, ui, include_narrower=include_narrower, major_only=major_only, cancer=cancer)

		# What each gene gets of each project, by fiscal year and paper.
		cursor.execute(
			f"""
			CREATE OR REPLACE TEMP TABLE gene_shares AS
			WITH expanded AS ({narrower_terms_sql(include_narrower)}),
			tied AS (
				SELECT DISTINCT r.pmid, r.b_id AS gene_id
				FROM pubtator3.relations AS r
				JOIN pubtator3.genes AS g ON g.gene_id = r.b_id
				WHERE r.a_type = 'Disease' AND r.b_type = 'Gene'
					AND r.a_id IN (SELECT narrower FROM expanded)
					AND r.pmid IN (SELECT pmid FROM term_weights)
			),
			gene_weights AS (
				SELECT pmid, gene_id, w.weight / count(*) OVER (PARTITION BY pmid) AS weight
				FROM tied
				JOIN term_weights AS w USING (pmid)
			),
			chosen AS (
				SELECT * FROM gene_weights WHERE gene_id IN (SELECT unnest($genes))
			),
			counted AS (
				SELECT DISTINCT core_project_num
				FROM reporter.project_publications
				WHERE pmid IN (SELECT pmid FROM chosen)
			),
			papers AS (
				SELECT DISTINCT l.core_project_num, l.pmid, a.year
				FROM reporter.project_publications AS l
				JOIN counted USING (core_project_num)
				JOIN pubmed.articles AS a ON a.pmid = l.pmid
				WHERE a.year IS NOT NULL
			),
			awards AS (
				SELECT core_project_num, fiscal_year, sum(total_cost) AS dollars
				FROM reporter.projects
				JOIN counted USING (core_project_num)
				WHERE subproject_id IS NULL AND fiscal_year IS NOT NULL AND total_cost IS NOT NULL
				GROUP BY ALL
			),
			per_paper AS (
				SELECT core_project_num, fiscal_year, any_value(w.dollars) / count(*) AS dollars
				FROM awards AS w
				JOIN papers AS p USING (core_project_num)
				WHERE p.year BETWEEN w.fiscal_year AND w.fiscal_year + $years
				GROUP BY ALL
			)
			SELECT c.gene_id, p.core_project_num, s.fiscal_year, p.pmid, s.dollars * c.weight AS dollars
			FROM per_paper AS s
			JOIN papers AS p USING (core_project_num)
			JOIN chosen AS c USING (pmid)
			WHERE p.year BETWEEN s.fiscal_year AND s.fiscal_year + $years
			""",
			{"uis": [ui], "genes": gene_ids, "years": DOLLAR_YEARS},
		)

		papers = dict(cursor.execute("SELECT gene_id, count(DISTINCT pmid) FROM gene_shares WHERE dollars > 0 GROUP BY gene_id").fetchall())
		by_gene = {}

		for gene_id, year, dollars in cursor.execute(
			"SELECT gene_id, fiscal_year, sum(dollars) FROM gene_shares GROUP BY ALL"
		).fetchall():
			by_gene.setdefault(gene_id, {})[year] = dollars

		top = {
			gene_id: TopProject(core_project_num=number, title=title, share=dollars / whole)
			for gene_id, number, dollars, whole, title in cursor.execute(
				"""
				WITH sums AS (
					SELECT gene_id, core_project_num, sum(dollars) AS dollars,
						sum(sum(dollars)) OVER (PARTITION BY gene_id) AS whole
					FROM gene_shares
					WHERE ($start::INTEGER IS NULL OR fiscal_year >= $start)
						AND ($end::INTEGER IS NULL OR fiscal_year <= $end)
					GROUP BY gene_id, core_project_num
					QUALIFY row_number() OVER (PARTITION BY gene_id ORDER BY sum(dollars) DESC, core_project_num) = 1
				)
				SELECT s.gene_id, s.core_project_num, s.dollars, s.whole, arg_max(p.title, p.fiscal_year)
				FROM sums AS s
				JOIN reporter.projects AS p USING (core_project_num)
				WHERE s.whole > 0 AND p.subproject_id IS NULL
				GROUP BY ALL
				""",
				{"start": start_year, "end": end_year},
			).fetchall()
		}
	finally:
		cursor.execute("DROP TABLE IF EXISTS gene_shares")
		cursor.execute("DROP TABLE IF EXISTS term_weights")

	genes = []

	for gene_id in gene_ids:
		enough = papers.get(gene_id, 0) >= MIN_DOLLAR_PAPERS
		dollars = [(year, round(by_gene.get(gene_id, {}).get(year, 0))) for year in years] if enough else None

		genes.append(
			GeneDollars(
				gene_id=gene_id,
				symbol=known[gene_id][0],
				name=known[gene_id][1],
				papers=papers.get(gene_id, 0),
				total=sum(amount for _, amount in dollars) if enough else None,
				dollars=dollars,
				top_project=top.get(gene_id) if enough else None,
			)
		)

	return TermGeneDollars(
		ui=ui,
		name=name,
		include_narrower=include_narrower,
		major_only=major_only,
		start_year=years[0] if years else None,
		end_year=years[-1] if years else None,
		genes=genes,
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
