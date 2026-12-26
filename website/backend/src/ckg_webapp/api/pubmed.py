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
	BreakdownYearModel,
	NamedTermModel,
	OverlapModel,
	SubtermCountsResponse,
	SubtermSeriesModel,
	TermYearModel,
	CoTopicsResponse,
	TopicSeriesModel,
	EvidenceGroupModel,
	FunderSeriesModel,
	FundingResponse,
	FundingYearModel,
	PeriodModel,
	LocationModel,
	PlaceModel,
	TreeBranchResponse,
	TreeChildrenResponse,
	TreeLocationsResponse,
	TreeNodeModel,
	TermAddedModel,
	TermGrowthModel,
	TermGrowthResponse,
	PublicationTypesPerYearResponse,
	PapersPerYearResponse,
	PublicationsPerYearResponse,
	SearchTermsResponse,
	TermModel,
	TermSeriesModel,
	TermsAddedResponse,
	YearCountModel,
	YearTotalsModel,
)
from ..services import (
	co_topics,
	funding,
	papers_per_year,
	publication_types_per_year,
	publications_per_year,
	search_terms,
	subterm_counts,
	term_growth,
	terms_added,
	tree_branch,
	tree_children,
	tree_locations,
	term_year_counts,
	yearly_totals,
)
from ..services.breakdown import DEFAULT_SUBTERMS, MAX_SUBTERMS
from ..services.cotopics import BRANCHES, DEFAULT_TOPICS, MAX_TOPICS
from ..services.funding import DEFAULT_FUNDERS, MAX_FUNDERS
from ..services.landscape import DEFAULT_MIN_PAPERS
from ..services.pubmed import MAX_TERMS, STORES
from ..services.tree import DEFAULT_BRANCH_PLACES, MAX_BRANCH_PLACES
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


def _subterm_series(series):
	return SubtermSeriesModel(
		ui=series.ui,
		name=series.name,
		has_subterms=series.has_subterms,
		total=series.total,
		fractional_total=round(series.fractional_total, 4),
		counts=[
			BreakdownYearModel(year=item.year, papers=item.papers, fractional=round(item.fractional, 4))
			for item in series.counts
		],
	)


@router.get(
	"/subterm-counts",
	response_model=SubtermCountsResponse,
	summary="Break a term's papers per year down by its subterms",
	description=(
		"Returns the term's papers per year and, for each of its direct "
		"subterms in the MeSH tree, papers per year counted two ways: in full "
		"(a paper counts once in every subterm it falls in, so subterms add "
		"up to more than the term) and fractionally (a paper in k subterms "
		"counts 1/k toward each, so the subterms and the unspecified papers "
		"add up to the term). The breakdown covers the term's branch: a "
		"subterm counts its papers at or below it within that branch. The "
		"subterms with the most papers are listed one by one, up to limit, "
		"and the rest grouped as one series."
	),
	operation_id="get_pubmed_subterm_counts",
	response_description="The term's papers per year, broken down by subterm.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, start_year after end_year, or a limit out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def subterm_counts_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term to break down.",
			examples=["D009371"],
		),
	],
	major_only: Annotated[
		bool,
		Query(description="Count papers only through headings that are major topics."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
	limit: Annotated[
		int,
		Query(
			ge=1,
			le=MAX_SUBTERMS,
			description="Most subterms listed one by one; the rest are grouped.",
		),
	] = DEFAULT_SUBTERMS,
) -> SubtermCountsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = subterm_counts(
			database.cursor(),
			term,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return SubtermCountsResponse(
		term=NamedTermModel(ui=result.term.ui, name=result.term.name),
		ancestors=[NamedTermModel(ui=item.ui, name=item.name) for item in result.ancestors],
		start_year=result.start_year,
		end_year=result.end_year,
		major_only=result.major_only,
		subterm_count=result.subterm_count,
		total=result.total,
		counts=[TermYearModel(year=year, papers=papers) for year, papers in result.counts],
		unspecified=_subterm_series(result.unspecified),
		subterms=[_subterm_series(series) for series in result.subterms],
		other=_subterm_series(result.other) if result.other else None,
		overlap=OverlapModel(in_subterms=result.overlap.in_subterms, in_several=result.overlap.in_several),
	)


@router.get(
	"/publication-types-per-year",
	response_model=PublicationTypesPerYearResponse,
	summary="Count a term's papers per year by kind of research",
	description=(
		"Returns the term's papers per year split into groups of MeSH "
		"publication types, in priority order from the strongest evidence: "
		"meta-analyses and systematic reviews, phase IV, III, II, and I "
		"trials, other randomized controlled trials, other clinical trials, "
		"reviews, case reports, and other papers. A paper with several types "
		"counts once, in the first group it belongs to, so the groups add up "
		"to the term's papers."
	),
	operation_id="get_pubmed_publication_types_per_year",
	response_description="The term's papers per year, by publication type group.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def publication_types_per_year_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term to count.",
			examples=["D009369"],
		),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count papers indexed with narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Count papers only through headings that are major topics."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
) -> PublicationTypesPerYearResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = publication_types_per_year(
			database.cursor(),
			term,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return PublicationTypesPerYearResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		total=result.total,
		counts=[TermYearModel(year=year, papers=papers) for year, papers in result.counts],
		groups=[
			EvidenceGroupModel(
				id=group.id,
				name=group.name,
				types=group.types,
				total=group.total,
				counts=[TermYearModel(year=year, papers=papers) for year, papers in group.counts],
			)
			for group in result.groups
		],
	)


_PERIOD = r"^\d{4}-\d{4}$"


def _period(text):
	if text is None:
		return None

	start, end = text.split("-")
	return int(start), int(end)


def _period_model(period):
	return PeriodModel(
		start_year=period.start_year,
		end_year=period.end_year,
		papers=period.papers,
		per_year=round(period.per_year, 4),
	)


@router.get(
	"/term-growth",
	response_model=TermGrowthResponse,
	summary="Compare every cancer term's papers in two periods",
	description=(
		"Returns every cancer term (under C04 Neoplasms) with its papers in an "
		"earlier and a recent period, narrower terms included, and how they "
		"changed: growth in average papers a year, and growth in the term's "
		"share of cancer papers, which is 0 for a term that keeps pace with "
		"cancer research as a whole. A term is listed only with papers in both "
		"periods and at least min_papers in the two together. By default the "
		"recent period is the newest five years that are not provisional, and "
		"the earlier period the five years before."
	),
	operation_id="get_pubmed_term_growth",
	response_description="Every cancer term's growth, the fastest gain in share first.",
	responses={
		422: {
			"description": "A malformed period, a period that ends before it starts, or periods with no cancer papers.",
			"content": {"application/json": {"example": {"detail": "The recent period starts after it ends: 2024-2020"}}},
		},
		**_UNAVAILABLE,
	},
)
def term_growth_endpoint(
	database: Annotated[Database, Depends(get_database)],
	earlier: Annotated[
		str | None,
		Query(pattern=_PERIOD, description="Earlier period, first and last year.", examples=["2014-2018"]),
	] = None,
	recent: Annotated[
		str | None,
		Query(pattern=_PERIOD, description="Recent period, first and last year.", examples=["2019-2023"]),
	] = None,
	major_only: Annotated[
		bool,
		Query(description="Count papers only through headings that are major topics."),
	] = False,
	min_papers: Annotated[
		int,
		Query(ge=1, le=1_000_000, description="Fewest papers, both periods together, for a term to be listed."),
	] = DEFAULT_MIN_PAPERS,
) -> TermGrowthResponse:
	database.require(*STORES)

	totals = database.memo(
		("pubmed.yearly_totals", major_only),
		lambda: yearly_totals(database.cursor(), major_only=major_only),
	)
	terms = database.memo(
		("landscape.term_year_counts", major_only),
		lambda: term_year_counts(database.cursor(), major_only=major_only),
	)

	try:
		result = term_growth(
			terms,
			totals,
			earlier=_period(earlier),
			recent=_period(recent),
			major_only=major_only,
			min_papers=min_papers,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: earlier=%s, recent=%s, error=%s", earlier, recent, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermGrowthResponse(
		earlier=_period_model(result.earlier),
		recent=_period_model(result.recent),
		growth=round(result.growth, 6),
		major_only=result.major_only,
		min_papers=result.min_papers,
		provisional_from=result.provisional_from,
		excluded=result.excluded,
		terms=[
			TermGrowthModel(
				ui=item.ui,
				name=item.name,
				tree_numbers=item.tree_numbers,
				earlier=_period_model(item.earlier),
				recent=_period_model(item.recent),
				growth=round(item.growth, 6),
				share_growth=round(item.share_growth, 6),
			)
			for item in result.terms
		],
	)


@router.get(
	"/co-topics",
	response_model=CoTopicsResponse,
	summary="Find the drugs or techniques studied with a term",
	description=(
		"Returns the MeSH descriptors from one branch, D (Chemicals and Drugs) "
		"or E (Analytical, Diagnostic and Therapeutic Techniques, and "
		"Equipment), indexed on the most of the term's papers, with papers per "
		"year for each and for the term. A co-topic counts as indexed, on any "
		"heading, without rolling up to broader descriptors. The term is "
		"matched with narrower terms unless include_narrower is false, and "
		"only as a major topic when major_only is true."
	),
	operation_id="get_pubmed_co_topics",
	response_description="The co-topics on the most of the term's papers, per year.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, an unknown branch, start_year after end_year, or a limit out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def co_topics_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	branch: Annotated[
		str,
		Query(pattern="^[DE]$", description="D for chemicals and drugs, E for techniques and equipment."),
	] = "D",
	include_narrower: Annotated[
		bool,
		Query(description="Also count papers indexed with narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Match the term only when it is a major topic of the paper."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_TOPICS, description="Most co-topics to return."),
	] = DEFAULT_TOPICS,
) -> CoTopicsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = co_topics(
			database.cursor(),
			term,
			branch=branch,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return CoTopicsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		branch=result.branch,
		branch_name=BRANCHES[result.branch],
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		total=result.total,
		with_topic=result.with_topic,
		counts=[TermYearModel(year=year, papers=papers) for year, papers in result.counts],
		topics=[
			TopicSeriesModel(
				ui=topic.ui,
				name=topic.name,
				total=topic.total,
				counts=[TermYearModel(year=year, papers=papers) for year, papers in topic.counts],
			)
			for topic in result.topics
		],
	)


@router.get(
	"/funding",
	response_model=FundingResponse,
	summary="Count a term's papers with grants, and its funders, per year",
	description=(
		"Returns the term's papers per year and how many list at least one "
		"grant, and the funders on the most of its papers, grouped by agency "
		"as PubMed records it or by the agency's country, with papers per "
		"year. A paper listing several funders counts for each. PubMed's grant "
		"lists are far from complete outside the NIH, so other funders look "
		"smaller than they are."
	),
	operation_id="get_pubmed_funding",
	response_description="The term's papers with grants, and its funders, per year.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, an unknown grouping, start_year after end_year, or a limit out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def funding_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	by: Annotated[
		str,
		Query(pattern="^(agency|country)$", description="Group funders by agency or by the agency's country."),
	] = "agency",
	include_narrower: Annotated[
		bool,
		Query(description="Also count papers indexed with narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Match the term only when it is a major topic of the paper."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_FUNDERS, description="Most funders to return."),
	] = DEFAULT_FUNDERS,
) -> FundingResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = funding(
			database.cursor(),
			term,
			by=by,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return FundingResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		by=result.by,
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		total=result.total,
		with_grant=result.with_grant,
		counts=[FundingYearModel(year=year, papers=papers, with_grant=with_grant) for year, papers, with_grant in result.counts],
		funders=[
			FunderSeriesModel(
				name=funder.name,
				total=funder.total,
				counts=[TermYearModel(year=year, papers=papers) for year, papers in funder.counts],
			)
			for funder in result.funders
		],
		other_funders=result.other_funders,
	)


def _place_model(place):
	return PlaceModel(tree_number=place.tree_number, ui=place.ui, name=place.name)


def _node_model(node):
	return TreeNodeModel(
		tree_number=node.tree_number,
		ui=node.ui,
		name=node.name,
		child_count=node.child_count,
		papers=node.papers,
		tree_numbers=node.tree_numbers,
	)


@router.get(
	"/tree/children",
	response_model=TreeChildrenResponse,
	summary="List what sits directly under a place in the MeSH tree",
	description=(
		"Returns the places directly under a tree number, each with its "
		"descriptor, how many places sit under it, its papers (with narrower "
		"terms, over all years), and every place its descriptor sits. Also "
		"returns the path from the top of the branch down to the parent."
	),
	operation_id="get_pubmed_tree_children",
	response_description="The children of the tree number, by tree number.",
	responses={
		404: {
			"description": "No descriptor has the tree number.",
			"content": {"application/json": {"example": {"detail": "No descriptor has tree number C04.999"}}},
		},
		422: {
			"description": "A value that is not shaped like a tree number.",
			"content": {"application/json": {"example": {"detail": "Not a tree number: 'C4'"}}},
		},
		**_UNAVAILABLE,
	},
)
def tree_children_endpoint(
	database: Annotated[Database, Depends(get_database)],
	parent: Annotated[
		str,
		Query(description="The tree number whose children to list.", examples=["C04.588"]),
	] = "C04",
) -> TreeChildrenResponse:
	database.require(*STORES)

	try:
		result = database.memo(("tree.children", parent), lambda: tree_children(database.cursor(), parent))
	except NotFoundError as exc:
		logger.warning("Unknown tree number: parent=%s, error=%s", parent, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: parent=%s, error=%s", parent, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TreeChildrenResponse(
		parent=_place_model(result.parent),
		ancestors=[_place_model(place) for place in result.ancestors],
		children=[_node_model(node) for node in result.children],
	)


@router.get(
	"/tree/branch",
	response_model=TreeBranchResponse,
	summary="List a branch of the MeSH tree, several levels at once",
	description=(
		"Returns a tree number and the places under it, as many whole levels "
		"as fit in limit and always at least one, each as tree/children "
		"gives it. total and total_levels say how much there is in all."
	),
	operation_id="get_pubmed_tree_branch",
	response_description="The branch, by tree number.",
	responses={
		404: {
			"description": "No descriptor has the tree number.",
			"content": {"application/json": {"example": {"detail": "No descriptor has tree number C04.999"}}},
		},
		422: {
			"description": "A value that is not shaped like a tree number, or a limit out of range.",
			"content": {"application/json": {"example": {"detail": "Not a tree number: 'C4'"}}},
		},
		**_UNAVAILABLE,
	},
)
def tree_branch_endpoint(
	database: Annotated[Database, Depends(get_database)],
	root: Annotated[
		str,
		Query(description="The tree number at the top of the branch.", examples=["C04.588.274"]),
	] = "C04",
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_BRANCH_PLACES, description="Most places to list, unless the first level alone has more."),
	] = DEFAULT_BRANCH_PLACES,
) -> TreeBranchResponse:
	database.require(*STORES)

	try:
		result = database.memo(("tree.branch", root, limit), lambda: tree_branch(database.cursor(), root, limit=limit))
	except NotFoundError as exc:
		logger.warning("Unknown tree number: root=%s, error=%s", root, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: root=%s, error=%s", root, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TreeBranchResponse(
		root=_node_model(result.root),
		ancestors=[_place_model(place) for place in result.ancestors],
		levels=result.levels,
		total_levels=result.total_levels,
		total=result.total,
		places=[_node_model(node) for node in result.places],
	)


@router.get(
	"/tree/locations",
	response_model=TreeLocationsResponse,
	summary="Find every place a term sits in the MeSH tree",
	description=(
		"Returns every tree number of a descriptor, each with the path from the "
		"top of its branch down, so a tree viewer can open the tree to it."
	),
	operation_id="get_pubmed_tree_locations",
	response_description="The term's places in the tree.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A value that is not a descriptor UI.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor UI: 'lung'"}}},
		},
		**_UNAVAILABLE,
	},
)
def tree_locations_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(description="MeSH descriptor UI of the term.", examples=["D008175"]),
	],
) -> TreeLocationsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = tree_locations(database.cursor(), term)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return TreeLocationsResponse(
		ui=result.ui,
		name=result.name,
		locations=[
			LocationModel(
				tree_number=location.tree_number,
				ancestors=[_place_model(place) for place in location.ancestors],
			)
			for location in result.locations
		],
	)


@router.get(
	"/terms-added",
	response_model=TermsAddedResponse,
	summary="List when each cancer term was added to MeSH",
	description=(
		"Returns the year every cancer term (under C04) was added to MeSH, and the "
		"year the first of its narrower terms was. Papers from before a term was "
		"added are mostly indexed with a broader one, so its counts start low. "
		"Needs only the mesh store."
	),
	operation_id="get_pubmed_terms_added",
	response_description="The cancer terms and the years they were added.",
	responses={
		503: {
			"description": "The mesh store is not configured, could not be opened, or was built before it kept these years.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'mesh' does not have the year each term was added. Build MeSH again (docs/local-setup/mesh.md)."},
				},
			},
		},
	},
)
def terms_added_endpoint(
	database: Annotated[Database, Depends(get_database)],
) -> TermsAddedResponse:
	database.require("mesh")

	terms = database.memo("terms_added", lambda: terms_added(database.cursor()))

	return TermsAddedResponse(
		terms=[
			TermAddedModel(ui=term.ui, name=term.name, year=term.year, oldest_narrower=term.oldest_narrower)
			for term in terms
		],
	)
