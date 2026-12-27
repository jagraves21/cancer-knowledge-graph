import logging
from typing import Annotated

from fastapi import (
	APIRouter,
	Depends,
	HTTPException,
	Query,
)
from pydantic import StringConstraints

from ..exceptions import InvalidRequestError, NotFoundError
from ..models import (
	GeneDollarsModel,
	GeneDollarsResponse,
	GeneModel,
	GenePaperModel,
	GenePapersResponse,
	GeneSeriesModel,
	NamedTermModel,
	TermGenesResponse,
	TermYearModel,
	TopProjectModel,
	YearDollarsModel,
)
from ..services import gene_dollars, gene_papers, term_genes
from ..services.genes import DEFAULT_GENES, DEFAULT_PAPERS, DOLLAR_STORES, MAX_GENES, MAX_PAPERS, MIN_DOLLAR_PAPERS, STORES
from ..services.reporter import cancer_descriptors
from ..stores import Database
from .dependencies import get_database


logger = logging.getLogger(__name__)


router = APIRouter(
	prefix="/genes",
	tags=["Genes"],
)


Term = Annotated[
	str,
	Query(pattern="^D[0-9]+$", description="MeSH descriptor UI.", examples=["D015464"]),
]
IncludeNarrower = Annotated[
	bool,
	Query(description="Also count papers on terms below the term in the MeSH tree, and genes tied to those terms."),
]
MajorOnly = Annotated[
	bool,
	Query(description="Match the term only when it is a major topic of the paper."),
]
StartYear = Annotated[
	int | None,
	Query(ge=1000, le=9999, description="First publication year to count."),
]
EndYear = Annotated[
	int | None,
	Query(ge=1000, le=9999, description="Last publication year to count."),
]


def _responses(missing, stores="pubtator3, pubmed, or mesh"):
	"""What a route answers when it cannot; ``missing`` describes its 404, and ``stores`` are what it needs."""
	return {
		404: {
			"description": missing,
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A missing or malformed ID, start_year after end_year, or a limit out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": f"The {stores} store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'pubtator3' is unavailable: No file at data/pubtator3/build/pubtator3.duckdb"},
				},
			},
		},
	}


@router.get(
	"/term-genes",
	response_model=TermGenesResponse,
	summary="Find the genes tied to a MeSH term",
	description=(
		"Returns the human genes that the most of the term's papers tie to it, with papers per year for each "
		"and for the term. PubTator3 finds the ties by machine in each paper's title and abstract, so a paper "
		"that names a gene only in its full text does not count. With include_narrower, a gene tied to a term "
		"below the term counts too."
	),
	operation_id="get_genes_term_genes",
	response_description="The genes in the most of the term's papers, per year.",
	responses=_responses("The term is not a MeSH descriptor."),
)
def term_genes_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Term,
	include_narrower: IncludeNarrower = True,
	major_only: MajorOnly = False,
	start_year: StartYear = None,
	end_year: EndYear = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_GENES, description="Most genes to return."),
	] = DEFAULT_GENES,
) -> TermGenesResponse:
	database.require(*STORES)

	try:
		result = term_genes(
			database.cursor(),
			term,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return TermGenesResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		start_year=result.start_year,
		end_year=result.end_year,
		total=result.total,
		with_gene=result.with_gene,
		all_genes=result.all_genes,
		counts=_years(result.counts),
		genes=[
			GeneSeriesModel(gene_id=gene.gene_id, symbol=gene.symbol, name=gene.name, total=gene.total, counts=_years(gene.counts))
			for gene in result.genes
		],
	)


@router.get(
	"/gene-papers",
	response_model=GenePapersResponse,
	summary="List the papers that tie a gene to a MeSH term",
	description=(
		"Returns the papers term-genes counts for one gene, newest first, one page at a time, each with the "
		"terms the gene is tied to in it."
	),
	operation_id="get_genes_gene_papers",
	response_description="A page of the papers that tie the gene to the term.",
	responses=_responses("The term is not a MeSH descriptor, or the gene is not a human gene."),
)
def gene_papers_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Term,
	gene: Annotated[
		str,
		Query(pattern="^[0-9]+$", description="NCBI Gene ID.", examples=["25"]),
	],
	include_narrower: IncludeNarrower = True,
	major_only: MajorOnly = False,
	start_year: StartYear = None,
	end_year: EndYear = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_PAPERS, description="Most papers to return."),
	] = DEFAULT_PAPERS,
	offset: Annotated[
		int,
		Query(ge=0, description="Papers to skip, for the next page."),
	] = 0,
) -> GenePapersResponse:
	database.require(*STORES)

	try:
		result = gene_papers(
			database.cursor(),
			term,
			gene,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
			offset=offset,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, gene=%s, error=%s", term, gene, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc
	except NotFoundError as exc:
		logger.warning("Not found: term=%s, gene=%s, error=%s", term, gene, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return GenePapersResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		gene=GeneModel(gene_id=result.gene_id, symbol=result.symbol, name=result.gene_name),
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		start_year=result.start_year,
		end_year=result.end_year,
		total=result.total,
		offset=result.offset,
		papers=[
			GenePaperModel(
				pmid=paper.pmid,
				year=paper.year,
				journal=paper.journal,
				cancers=[NamedTermModel(ui=ui, name=name) for ui, name in paper.cancers],
			)
			for paper in result.papers
		],
	)


@router.get(
	"/gene-dollars",
	response_model=GeneDollarsResponse,
	summary="Trace NIH's dollars to genes within a cancer term",
	description=(
		"Returns NIH's dollars for each of some genes in a term, per fiscal year. Each fiscal year of a project's "
		"dollars is shared equally among the papers it published from that year through three years later. A "
		"paper's share goes to its cancer terms equally, and the term's part then to the genes the paper ties to "
		"it, equally. term-dollars shares a project's dollars among its papers of any year instead, and genes tied "
		"to no paper here take none, so genes' dollars do not add up to it. A gene with fewer than min_papers "
		"papers that got dollars has none given, since one project could make them up."
	),
	operation_id="get_genes_gene_dollars",
	response_description="The genes' dollars per fiscal year.",
	responses=_responses(
		"The term is not a MeSH descriptor, or a gene is not a human gene.",
		stores="pubtator3, pubmed, mesh, or reporter",
	),
)
def gene_dollars_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Term,
	gene: Annotated[
		list[Annotated[str, StringConstraints(pattern="^[0-9]+$")]],
		Query(min_length=1, max_length=MAX_GENES, description="NCBI Gene ID; repeat it for more genes.", examples=[["25"]]),
	],
	include_narrower: IncludeNarrower = True,
	major_only: MajorOnly = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to sum."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to sum."),
	] = None,
) -> GeneDollarsResponse:
	database.require(*DOLLAR_STORES)

	cursor = database.cursor()
	cancer = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(cursor))

	try:
		result = gene_dollars(
			cursor,
			term,
			gene,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			cancer=cancer,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, genes=%s, error=%s", term, gene, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc
	except NotFoundError as exc:
		logger.warning("Not found: term=%s, genes=%s, error=%s", term, gene, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return GeneDollarsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		start_year=result.start_year,
		end_year=result.end_year,
		min_papers=MIN_DOLLAR_PAPERS,
		genes=[_gene_dollars_model(item) for item in result.genes],
	)


def _gene_dollars_model(item):
	top = item.top_project

	return GeneDollarsModel(
		gene_id=item.gene_id,
		symbol=item.symbol,
		name=item.name,
		papers=item.papers,
		total=item.total,
		dollars=None if item.dollars is None else [YearDollarsModel(fiscal_year=year, dollars=dollars) for year, dollars in item.dollars],
		top_project=top and TopProjectModel(core_project_num=top.core_project_num, title=top.title, share=round(top.share, 4)),
	)


def _years(counts):
	return [TermYearModel(year=year, papers=papers) for year, papers in counts]
