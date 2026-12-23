import logging
from typing import Annotated, Literal

from fastapi import (
	APIRouter,
	Depends,
	HTTPException,
	Path,
	Query,
)

from ..exceptions import InvalidRequestError, NotFoundError
from ..models import (
	PaperGrantModel,
	ProjectPaperModel,
	ProjectResponse,
	ProjectTrialModel,
	ProjectTrialsResponse,
	ProjectYearModel,
	RecipientModel,
	TermInvestigatorsResponse,
	TermRecipientsResponse,
	YearInvestigatorsModel,
	TermPaperModel,
	TermPapersResponse,
	CancerCategoriesResponse,
	CancerCategoryModel,
	CancerTermDollarsResponse,
	DollarGroupModel,
	DollarsPerYearResponse,
	InstituteSeriesModel,
	NamedTermModel,
	TermDollarsByResponse,
	TermDollarsResponse,
	TermFundingModel,
	TermYearDollarsModel,
	YearAwardsModel,
	YearDollarsModel,
)
from ..services import cancer_category_dollars, cancer_term_dollars, dollars_per_year, term_dollars, project, project_trials, term_dollars_by, term_investigators, term_papers, term_recipients, yearly_totals
from ..services.landscape import default_periods
from ..services.papers import DEFAULT_PAPERS, MAX_PAPERS
from ..services.projects import DEFAULT_PROJECT_PAPERS, MAX_PROJECT_PAPERS
from ..services.recipients import DEFAULT_RECIPIENTS, MAX_RECIPIENTS
from ..services.reporter import (
	DEFAULT_GROUPS,
	DEFAULT_MIN_LINKED_PAPERS,
	DEFAULT_INSTITUTES,
	MAX_GROUPS,
	MAX_INSTITUTES,
	STORES,
	TERM_STORES,
	cancer_descriptors,
)
from ..services.trial_records import DEFAULT_PROJECT_TRIALS, MAX_PROJECT_TRIALS
from ..stores import Database
from .clinicaltrials import trial_date
from .dependencies import get_database


logger = logging.getLogger(__name__)


router = APIRouter(
	prefix="/reporter",
	tags=["RePORTER"],
)

_UNAVAILABLE = {
	503: {
		"description": "The reporter store is not configured or could not be opened.",
		"content": {
			"application/json": {
				"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
			},
		},
	},
}


@router.get(
	"/dollars-per-year",
	response_model=DollarsPerYearResponse,
	summary="Sum NIH's dollars per fiscal year, and by institute",
	description=(
		"Returns the dollars NIH awarded each fiscal year, and the number of "
		"awards, with the institutes and centers that paid the most and their "
		"dollars per year. The parts of center grants are not counted on their "
		"own, since their parent's dollars include them."
	),
	operation_id="get_reporter_dollars_per_year",
	response_description="NIH's dollars per fiscal year, in all and by institute.",
	responses={
		422: {
			"description": "start_year after end_year, or a limit out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def dollars_per_year_endpoint(
	database: Annotated[Database, Depends(get_database)],
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to sum."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to sum."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_INSTITUTES, description="Most institutes to return."),
	] = DEFAULT_INSTITUTES,
) -> DollarsPerYearResponse:
	database.require(*STORES)

	try:
		result = dollars_per_year(database.cursor(), start_year=start_year, end_year=end_year, limit=limit)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: start_year=%s, end_year=%s, error=%s", start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return DollarsPerYearResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		total=result.total,
		dollars=[YearAwardsModel(fiscal_year=year, dollars=dollars, awards=awards) for year, dollars, awards in result.dollars],
		institutes=[
			InstituteSeriesModel(
				name=institute.name,
				total=institute.total,
				dollars=[YearDollarsModel(fiscal_year=year, dollars=dollars) for year, dollars in institute.dollars],
			)
			for institute in result.institutes
		],
		other_institutes=result.other_institutes,
	)


@router.get(
	"/term-dollars",
	response_model=TermDollarsResponse,
	summary="Trace NIH's dollars to a cancer term through papers, per fiscal year",
	description=(
		"Returns the dollars NIH spent on a cancer term each fiscal year. A "
		"project has no MeSH terms, so its dollars each year are shared "
		"equally among the papers it lists in the PubMed store, and each "
		"paper's share among its cancer terms; the term gets the part that "
		"falls on it, or with include_narrower on it and its narrower terms. "
		"A term outside the cancer tree gets none."
	),
	operation_id="get_reporter_term_dollars",
	response_description="The term's dollars per fiscal year.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The pubmed, mesh, or reporter store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
				},
			},
		},
	},
)
def term_dollars_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count the term's narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Take only a paper's major topics as its cancer terms."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to sum."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to sum."),
	] = None,
) -> TermDollarsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*TERM_STORES)

	cursor = database.cursor()
	cancer = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(cursor))

	try:
		result = term_dollars(
			cursor,
			term,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			cancer=cancer,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermDollarsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		total=result.total,
		papers=result.papers,
		projects=result.projects,
		dollars=[
			TermYearDollarsModel(fiscal_year=year, dollars=dollars, projects=projects)
			for year, dollars, projects in result.dollars
		],
	)


@router.get(
	"/term-dollars-by",
	response_model=TermDollarsByResponse,
	summary="Split a cancer term's NIH dollars by institute, kind of grant, activity code, or award type",
	description=(
		"Returns a cancer term's dollars per fiscal year, traced through papers as term-dollars does, "
		"split into groups. institute splits each award by the shares its institutes paid; kind groups "
		"activity codes into research projects (R and DP codes), centers and program projects (P), "
		"cooperative agreements (U), small business (R41 to R44, U43, U44, SB1), training and careers "
		"(T, F, K, and D), intramural research (Z), contracts (N and Y), and other; activity gives the "
		"codes themselves, such as R01 or P30; award splits new awards, renewals, continuing years, and "
		"supplements and other changes. The groups and other_dollars add up to the term's dollars."
	),
	operation_id="get_reporter_term_dollars_by",
	response_description="The term's dollars per fiscal year, by group.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, an unknown split, a limit out of range, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The pubmed, mesh, or reporter store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
				},
			},
		},
	},
)
def term_dollars_by_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	by: Annotated[
		Literal["institute", "kind", "activity", "award"],
		Query(description="How to split the dollars."),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count the term's narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Take only a paper's major topics as its cancer terms."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to sum."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to sum."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_GROUPS, description="Most institutes or activity codes to return; kinds and award types are always all returned."),
	] = DEFAULT_GROUPS,
) -> TermDollarsByResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*TERM_STORES)

	cursor = database.cursor()
	cancer = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(cursor))

	try:
		result = term_dollars_by(
			cursor,
			term,
			by,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
			cancer=cancer,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, by=%s, start_year=%s, end_year=%s, error=%s", term, by, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermDollarsByResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		by=result.by,
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		total=result.total,
		groups=[
			DollarGroupModel(
				key=group.key,
				name=group.name,
				total=group.total,
				dollars=[YearDollarsModel(fiscal_year=year, dollars=dollars) for year, dollars in group.dollars],
			)
			for group in result.groups
		],
		other_total=result.other_total,
		other_dollars=[YearDollarsModel(fiscal_year=year, dollars=dollars) for year, dollars in result.other_dollars],
		other_groups=result.other_groups,
	)


_TERM_RESPONSES = {
	404: {
		"description": "The term is not a MeSH descriptor.",
		"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
	},
	422: {
		"description": "A malformed UI, an unknown split, a limit out of range, or start_year after end_year.",
		"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
	},
	503: {
		"description": "The pubmed, mesh, or reporter store is not configured or could not be opened.",
		"content": {
			"application/json": {
				"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
			},
		},
	},
}


@router.get(
	"/term-recipients",
	response_model=TermRecipientsResponse,
	summary="List the organizations, states, countries, or investigators that received a cancer term's NIH dollars",
	description=(
		"Returns who and where a cancer term's NIH dollars went over the fiscal years, traced through papers "
		"as term-dollars does: the organizations that received the awards (told apart by NIH's ID for them, "
		"with their most recent name), every US state, DC, and territory, the countries, or the principal "
		"investigators, who share each award's dollars equally. Recipients come most dollars first, up to "
		"limit, except states, which are all returned. NIH's own labs have no state, so their dollars are "
		"in unknown_total for state; dollars outside the United States are in abroad_total."
	),
	operation_id="get_reporter_term_recipients",
	response_description="The term's recipients, most dollars first.",
	responses=_TERM_RESPONSES,
)
def term_recipients_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	by: Annotated[
		Literal["organization", "state", "country", "investigator"],
		Query(description="Who or where."),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count the term's narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Take only a paper's major topics as its cancer terms."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to sum."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to sum."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_RECIPIENTS, description="Most organizations, countries, or investigators to return; states are always all returned."),
	] = DEFAULT_RECIPIENTS,
) -> TermRecipientsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*TERM_STORES)

	cursor = database.cursor()
	cancer = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(cursor))

	try:
		result = term_recipients(
			cursor,
			term,
			by,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
			cancer=cancer,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, by=%s, start_year=%s, end_year=%s, error=%s", term, by, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermRecipientsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		by=result.by,
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		total=result.total,
		recipients=[
			RecipientModel(
				key=recipient.key,
				name=recipient.name,
				dollars=recipient.dollars,
				projects=recipient.projects,
				city=recipient.city,
				state=recipient.state,
				country=recipient.country,
				organization=recipient.organization,
			)
			for recipient in result.recipients
		],
		other_total=result.other_total,
		other_recipients=result.other_recipients,
		unknown_total=result.unknown_total,
		abroad_total=result.abroad_total,
	)


@router.get(
	"/term-investigators",
	response_model=TermInvestigatorsResponse,
	summary="Count the principal investigators on a cancer term's NIH awards per fiscal year",
	description=(
		"Returns, per fiscal year, how many principal investigators lead an award with dollars for the term "
		"(traced through papers as term-dollars does), and how many of them lead an NIH award for the first "
		"time, for any term. New investigators are counted from new_from, five years after the store's first "
		"year, since before that a PI's first year in the store is often not their first award."
	),
	operation_id="get_reporter_term_investigators",
	response_description="The term's investigators per fiscal year.",
	responses=_TERM_RESPONSES,
)
def term_investigators_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count the term's narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Take only a paper's major topics as its cancer terms."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to count."),
	] = None,
) -> TermInvestigatorsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*TERM_STORES)

	cursor = database.cursor()
	cancer = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(cursor))

	try:
		result = term_investigators(
			cursor,
			term,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			cancer=cancer,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermInvestigatorsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		investigators=result.investigators,
		new_from=result.new_from,
		years=[
			YearInvestigatorsModel(
				fiscal_year=year.fiscal_year,
				investigators=year.investigators,
				new_investigators=year.new_investigators,
			)
			for year in result.years
		],
	)


def _funding_model(term):
	return TermFundingModel(
		ui=term.ui,
		name=term.name,
		tree_numbers=term.tree_numbers,
		dollars=term.dollars,
		papers=term.papers,
		paper_share=term.paper_share,
	)


@router.get(
	"/cancer-term-dollars",
	response_model=CancerTermDollarsResponse,
	summary="List every cancer term's NIH dollars and papers over a span of years",
	description=(
		"Returns every cancer term under C04 with its NIH dollars over the fiscal years, traced through "
		"papers as term-dollars does (narrower terms included), and its papers published in those years "
		"that a project NIH paid for in them lists, for papers per $1M. Center grants (P30 and P50) are "
		"left out of both unless include_centers is set, since one center grant can list tens of thousands "
		"of papers. Neoplasms itself is all_cancer, the rate to compare with. Without start_year and "
		"end_year, the years are term-growth's default recent period."
	),
	operation_id="get_reporter_cancer_term_dollars",
	response_description="Every cancer term's dollars and papers.",
	responses={
		422: {
			"description": "start_year after end_year, only one of them, or min_papers out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The pubmed, mesh, or reporter store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
				},
			},
		},
	},
)
def cancer_term_dollars_endpoint(
	database: Annotated[Database, Depends(get_database)],
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year of dollars and first year of papers."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year of dollars and last year of papers."),
	] = None,
	include_centers: Annotated[
		bool,
		Query(description="Count center grants (P30 and P50) too."),
	] = False,
	major_only: Annotated[
		bool,
		Query(description="Take only a paper's major topics as its cancer terms."),
	] = False,
	min_papers: Annotated[
		int,
		Query(ge=1, description="The fewest papers a term needs to be listed."),
	] = DEFAULT_MIN_LINKED_PAPERS,
) -> CancerTermDollarsResponse:
	if (start_year is None) != (end_year is None):
		raise HTTPException(status_code=422, detail="Give both start_year and end_year, or neither")

	database.require(*TERM_STORES)

	cursor = database.cursor()

	if start_year is None:
		totals = database.memo(("pubmed.yearly_totals", False), lambda: yearly_totals(database.cursor(), major_only=False))

		if not totals:
			raise HTTPException(status_code=422, detail="There are no papers to take the default years from")

		start_year, end_year = default_periods(totals[-1].year)[1]

	cancer = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(cursor))

	try:
		result = cancer_term_dollars(
			cursor,
			start_year=start_year,
			end_year=end_year,
			include_centers=include_centers,
			major_only=major_only,
			min_papers=min_papers,
			cancer=cancer,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: start_year=%s, end_year=%s, error=%s", start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return CancerTermDollarsResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		include_centers=result.include_centers,
		major_only=result.major_only,
		min_papers=result.min_papers,
		all_cancer=_funding_model(result.all_cancer),
		terms=[_funding_model(term) for term in result.terms],
		excluded=result.excluded,
	)


@router.get(
	"/cancer-categories",
	response_model=CancerCategoriesResponse,
	summary="Sum NIH's dollars in its own cancer categories",
	description=(
		"Returns the dollars NIH awarded over a span of fiscal years in each of its own cancer "
		"spending categories, such as Cancer, Lung Cancer, and Pediatric Cancer. NIH's RCDC system "
		"gives each award its categories from the award's text, from FY2008 on, and an award counts "
		"in full in every category it has, so the categories overlap. Each category comes with the "
		"MeSH term it matches, when one does. Without years, the span is the five newest fiscal "
		"years with dollars."
	),
	operation_id="get_reporter_cancer_categories",
	response_description="NIH's dollars per cancer category.",
	responses={
		422: {
			"description": "Only one of the years, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		**_UNAVAILABLE,
	},
)
def cancer_categories_endpoint(
	database: Annotated[Database, Depends(get_database)],
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First fiscal year to sum; give end_year too."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last fiscal year to sum; give start_year too."),
	] = None,
) -> CancerCategoriesResponse:
	database.require(*STORES)

	try:
		result = cancer_category_dollars(database.cursor(), start_year=start_year, end_year=end_year)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: start_year=%s, end_year=%s, error=%s", start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return CancerCategoriesResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		categories=[
			CancerCategoryModel(
				name=item.category.name,
				names=list(item.category.names),
				ui=item.category.ui,
				first_year=item.first_year,
				dollars=item.dollars,
				awards=item.awards,
			)
			for item in result.categories
		],
	)


@router.get(
	"/term-papers",
	response_model=TermPapersResponse,
	summary="List a term's papers that NIH projects list, with those projects",
	description=(
		"Returns a term's papers that some NIH project lists in RePORTER, newest first, one page at "
		"a time. Each paper comes with the projects that list it: number, title, activity code, "
		"institute, organization, fiscal years, and dollars. A paper is the term's when one of its "
		"MeSH terms is the term, or with include_narrower one at or below it."
	),
	operation_id="get_reporter_term_papers",
	response_description="One page of the term's papers, with their projects.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, start_year after end_year, or a limit or offset out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The pubmed, mesh, or reporter store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
				},
			},
		},
	},
)
def term_papers_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count papers with the term's narrower terms."),
	] = True,
	major_only: Annotated[
		bool,
		Query(description="Count a paper only when the term is one of its major topics."),
	] = False,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First publication year."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last publication year."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_PAPERS, description="Most papers to return."),
	] = DEFAULT_PAPERS,
	offset: Annotated[
		int,
		Query(ge=0, description="Papers to skip, for the next page."),
	] = 0,
) -> TermPapersResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*TERM_STORES)

	try:
		result = term_papers(
			database.cursor(),
			term,
			include_narrower=include_narrower,
			major_only=major_only,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
			offset=offset,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermPapersResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		major_only=result.major_only,
		start_year=result.start_year,
		end_year=result.end_year,
		total=result.total,
		offset=result.offset,
		papers=[
			TermPaperModel(
				pmid=paper.pmid,
				year=paper.year,
				journal=paper.journal,
				grants=[
					PaperGrantModel(
						core_project_num=grant.core_project_num,
						title=grant.title,
						activity=grant.activity,
						institute=grant.institute,
						organization=grant.organization,
						first_year=grant.first_year,
						last_year=grant.last_year,
						dollars=grant.dollars,
					)
					for grant in paper.grants
				],
			)
			for paper in result.papers
		],
	)


@router.get(
	"/projects/{core_project_num}",
	response_model=ProjectResponse,
	summary="Describe one NIH project, with its dollars per year and its papers",
	description=(
		"Returns one NIH project by core project number: its title, activity code, institute, "
		"organization, principal investigators, and dates from its newest fiscal year, its dollars "
		"per fiscal year, and one page of the papers RePORTER lists for it, newest first, with their "
		"year and journal when the PubMed store has them."
	),
	operation_id="get_reporter_project",
	response_description="The project, with a page of its papers.",
	responses={
		404: {
			"description": "The RePORTER store has no such project.",
			"content": {"application/json": {"example": {"detail": "Not an NIH project in the RePORTER store: R01CA999999"}}},
		},
		422: {
			"description": "A malformed project number, or a limit or offset out of range.",
			"content": {"application/json": {"example": {"detail": "Not a core project number: 'lung'"}}},
		},
		503: {
			"description": "The pubmed or reporter store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {"detail": "Store 'reporter' is unavailable: No file at data/reporter/build/reporter.duckdb"},
				},
			},
		},
	},
)
def project_endpoint(
	database: Annotated[Database, Depends(get_database)],
	core_project_num: Annotated[
		str,
		Path(description="The project's core number.", examples=["R01CA288849"]),
	],
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_PROJECT_PAPERS, description="Most papers to return."),
	] = DEFAULT_PROJECT_PAPERS,
	offset: Annotated[
		int,
		Query(ge=0, description="Papers to skip, for the next page."),
	] = 0,
) -> ProjectResponse:
	if not core_project_num.isalnum() or len(core_project_num) > 20:
		raise HTTPException(status_code=422, detail=f"Not a core project number: {core_project_num!r}")

	database.require("pubmed", "reporter")

	try:
		result = project(database.cursor(), core_project_num.upper(), limit=limit, offset=offset)
	except NotFoundError as exc:
		logger.warning("Unknown project: core_project_num=%s, error=%s", core_project_num, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return ProjectResponse(
		core_project_num=result.core_project_num,
		application_id=result.application_id,
		title=result.title,
		activity=result.activity,
		institute=result.institute,
		organization=result.organization,
		city=result.city,
		state=result.state,
		country=result.country,
		investigators=result.investigators,
		project_start=result.project_start,
		project_end=result.project_end,
		total=result.total,
		years=[ProjectYearModel(fiscal_year=item.fiscal_year, dollars=item.dollars, award=item.award) for item in result.years],
		papers_total=result.papers_total,
		papers_in_pubmed=result.papers_in_pubmed,
		offset=result.offset,
		papers=[
			ProjectPaperModel(pmid=paper.pmid, year=paper.year, journal=paper.journal, in_pubmed=paper.in_pubmed)
			for paper in result.papers
		],
	)


@router.get(
	"/projects/{core_project_num}/trials",
	response_model=ProjectTrialsResponse,
	summary="List the clinical trials tied to one NIH project",
	description=(
		"Returns the clinical trials tied to an NIH project, latest start first: those whose sponsor "
		"lists the project's number on ClinicalTrials.gov, and those RePORTER ties to it. Observational "
		"studies and expanded access programs are only counted. Without the ClinicalTrials.gov store, "
		"the list has only RePORTER's studies, of every type, with no phase or start. A number with no "
		"trials has an empty list, whether or not the RePORTER store has the project."
	),
	operation_id="get_reporter_project_trials",
	response_description="One page of the project's trials.",
	responses={
		422: {
			"description": "A malformed project number, or a limit or offset out of range.",
			"content": {"application/json": {"example": {"detail": "Not a core project number: 'lung'"}}},
		},
		**_UNAVAILABLE,
	},
)
def project_trials_endpoint(
	database: Annotated[Database, Depends(get_database)],
	core_project_num: Annotated[
		str,
		Path(description="The project's core number.", examples=["R01CA288849"]),
	],
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_PROJECT_TRIALS, description="Most trials to return."),
	] = DEFAULT_PROJECT_TRIALS,
	offset: Annotated[
		int,
		Query(ge=0, description="Trials to skip, for the next page."),
	] = 0,
) -> ProjectTrialsResponse:
	if not core_project_num.isalnum() or len(core_project_num) > 20:
		raise HTTPException(status_code=422, detail=f"Not a core project number: {core_project_num!r}")

	database.require("reporter")
	open_stores = {name for name, status in database.statuses().items() if status.available}

	result = project_trials(
		database.cursor(),
		core_project_num.upper(),
		clinicaltrials="clinicaltrials" in open_stores,
		limit=limit,
		offset=offset,
	)

	return ProjectTrialsResponse(
		core_project_num=result.core_project_num,
		total=result.total,
		other_studies=result.other_studies,
		offset=result.offset,
		trials=[
			ProjectTrialModel(
				nct_id=item.nct_id,
				title=item.title,
				phase=item.phase,
				status=item.status,
				start=trial_date(item.start),
				in_clinicaltrials=item.in_clinicaltrials,
				listed_by_sponsor=item.listed_by_sponsor,
				listed_by_reporter=item.listed_by_reporter,
			)
			for item in result.trials
		],
	)
