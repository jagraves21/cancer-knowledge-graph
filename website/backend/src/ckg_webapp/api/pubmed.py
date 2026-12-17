import logging
from typing import Annotated

from fastapi import (
	APIRouter,
	Depends,
	HTTPException,
	Query,
)

from ..exceptions import InvalidRequestError, NotFoundError
from ..models import (
	PapersPerYearResponse,
	PublicationsPerYearResponse,
	SearchTermsResponse,
	TermModel,
	TermSeriesModel,
	YearCountModel,
	YearTotalsModel,
)
from ..services import (
	papers_per_year,
	publications_per_year,
	search_terms,
	yearly_totals,
)
from ..services.pubmed import MAX_TERMS, STORES
from ..stores import Database
from .dependencies import get_database


logger = logging.getLogger(__name__)


router = APIRouter(
	prefix="/pubmed",
	tags=["PubMed"],
)

_UNAVAILABLE = {
	503: {
		"description": "The pubmed or mesh store is not configured or could not be opened.",
		"content": {
			"application/json": {
				"example": {"detail": "Store 'mesh' is unavailable: No file at data/mesh/build2026/mesh.duckdb"},
			},
		},
	},
}


@router.get(
	"/terms",
	response_model=SearchTermsResponse,
	summary="Search cancer terms",
	description=(
		"Finds MeSH descriptors under C04 Neoplasms whose name contains q "
		"(case ignored). Names starting with q come first, then the "
		"most-studied. Each term's paper count includes narrower terms. "
		"An empty q lists the most-studied cancer terms."
	),
	operation_id="search_pubmed_terms",
	response_description="The matching cancer terms.",
	responses=_UNAVAILABLE,
)
def search_terms_endpoint(
	database: Annotated[Database, Depends(get_database)],
	q: Annotated[
		str,
		Query(
			max_length=100,
			description="Text to find in term names, such as lung.",
			examples=["lung"],
		),
	] = "",
	limit: Annotated[
		int,
		Query(
			ge=1,
			le=100,
			description="Most terms to return.",
		),
	] = 20,
) -> SearchTermsResponse:
	database.require(*STORES)

	terms = search_terms(database.cursor(), q, limit)

	return SearchTermsResponse(
		query=q,
		terms=[
			TermModel(ui=term.ui, name=term.name, tree_numbers=term.tree_numbers, papers=term.papers)
			for term in terms
		],
	)


@router.get(
	"/publications-per-year",
	response_model=PublicationsPerYearResponse,
	summary="Count papers per year for MeSH terms",
	description=(
		"Returns one series of yearly paper counts per term, in request "
		"order. With include_narrower (the default) a term also counts "
		"papers indexed with any descriptor below it in the MeSH tree, as "
		"PubMed's own MeSH search does. With major_only a paper counts only "
		"when the matching term is one of its major topics. Every year in the range gets a "
		"count, zeros included; without start_year and end_year the range "
		"is the first to the last year any of the terms has a paper."
	),
	operation_id="get_pubmed_publications_per_year",
	response_description="Yearly paper counts per term.",
	responses={
		404: {
			"description": "A term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "No terms, too many terms, a malformed UI, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def publications_per_year_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		list[str],
		Query(
			min_length=1,
			max_length=MAX_TERMS,
			description=f"MeSH descriptor UIs; repeat for several (at most {MAX_TERMS}).",
			examples=[["D008175", "D001943"]],
		),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count papers indexed with narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Count a paper only when the term (or a narrower one) is a major topic of it."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
) -> PublicationsPerYearResponse:
	for ui in term:
		if not ui.startswith("D") or not ui[1:].isdigit():
			raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {ui!r}")

	database.require(*STORES)

	try:
		result = publications_per_year(
			database.cursor(),
			term,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
		)
	except NotFoundError as exc:
		logger.warning("Unknown terms: terms=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning(
			"Invalid request: terms=%s, start_year=%s, end_year=%s, error=%s",
			term,
			start_year,
			end_year,
			exc,
		)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return PublicationsPerYearResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		series=[
			TermSeriesModel(
				ui=series.ui,
				name=series.name,
				total=series.total,
				counts=[YearCountModel(year=year, papers=papers) for year, papers in series.counts],
			)
			for series in result.series
		],
	)


@router.get(
	"/papers-per-year",
	response_model=PapersPerYearResponse,
	summary="Count all papers and cancer papers per year",
	description=(
		"Returns, for every year, all papers, the papers indexed with MeSH "
		"terms, and the papers indexed with a cancer term (under C04 "
		"Neoplasms) or a narrower one. These are the denominators for a "
		"term's share of all papers and of cancer papers. Every year in "
		"the range gets an entry, zeros included; without start_year and "
		"end_year the range is the first to the last year in the database. "
		"provisional_from marks the newest years, which are still being indexed. "
		"With major_only, indexed and cancer papers count major topics only."
	),
	operation_id="get_pubmed_papers_per_year",
	response_description="Yearly totals.",
	responses={
		422: {
			"description": "start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def papers_per_year_endpoint(
	database: Annotated[Database, Depends(get_database)],
	major_only: Annotated[
		bool,
		Query(description="Count indexed and cancer papers by major topics only, to match terms counted with major_only."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
) -> PapersPerYearResponse:
	database.require(*STORES)

	# The same for every request, and slow on all of PubMed: computed once.
	totals = database.memo(
		("pubmed.yearly_totals", major_only),
		lambda: yearly_totals(database.cursor(), major_only=major_only),
	)

	try:
		result = papers_per_year(totals, major_only=major_only, start_year=start_year, end_year=end_year)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: start_year=%s, end_year=%s, error=%s", start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return PapersPerYearResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		major_only=result.major_only,
		provisional_from=result.provisional_from,
		counts=[
			YearTotalsModel(
				year=item.year,
				papers=item.papers,
				indexed_papers=item.indexed_papers,
				cancer_papers=item.cancer_papers,
			)
			for item in result.counts
		],
	)
