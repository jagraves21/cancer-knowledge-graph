import logging
from typing import Annotated, Literal

from fastapi import (
	APIRouter,
	Depends,
	HTTPException,
	Query,
)

from ..exceptions import InvalidRequestError, NotFoundError
from ..models import (
	NamedTermModel,
	TermTreatmentsResponse,
	TermTrialsByResponse,
	TermTrialsModel,
	TreatmentSeriesModel,
	TrialGroupModel,
	TrialsPerYearResponse,
	YearTrialsModel,
)
from ..services import term_treatments, term_trials_by, trial_totals, trials_per_year
from ..services.pubmed import MAX_TERMS
from ..services.reporter import cancer_descriptors
from ..services.trials import DEFAULT_TREATMENTS, MAX_TREATMENTS, STORES, TREATMENT_BRANCHES
from ..stores import Database
from .dependencies import get_database


logger = logging.getLogger(__name__)


router = APIRouter(
	prefix="/clinicaltrials",
	tags=["ClinicalTrials.gov"],
)


@router.get(
	"/trials-per-year",
	response_model=TrialsPerYearResponse,
	summary="Count clinical trials started per year for MeSH terms",
	description=(
		"Returns one series per term: the interventional trials that started "
		"each year with the term among their conditions, or with "
		"include_narrower the term or one below it in the MeSH tree. "
		"cancer_trials counts the trials of any cancer term, for shares. "
		"Trials with no start date, or due to start after the day of the "
		"data, are left out."
	),
	operation_id="get_clinicaltrials_trials_per_year",
	response_description="Trials started per year, one series per term.",
	responses={
		404: {
			"description": "A term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "No terms, too many, a malformed UI, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The clinicaltrials or mesh store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {
						"detail": "Store 'clinicaltrials' is unavailable: No file at data/clinicaltrials/build/clinicaltrials.duckdb"
					},
				},
			},
		},
	},
)
def trials_per_year_endpoint(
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
		Query(description="Also count trials of terms below each term in the MeSH tree."),
	] = True,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
) -> TrialsPerYearResponse:
	for ui in term:
		if not ui.startswith("D") or not ui[1:].isdigit():
			raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {ui!r}")

	database.require(*STORES)

	totals = _totals(database)

	try:
		result = trials_per_year(
			database.cursor(),
			term,
			totals,
			include_narrower=include_narrower,
			start_year=start_year,
			end_year=end_year,
		)
	except NotFoundError as exc:
		logger.warning("Unknown terms: terms=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: terms=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TrialsPerYearResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		provisional_from=result.provisional_from,
		series=[
			TermTrialsModel(
				ui=item.ui,
				name=item.name,
				total=item.total,
				counts=_counts(item.counts),
			)
			for item in result.series
		],
		cancer_trials=_counts(result.cancer_trials),
	)


@router.get(
	"/term-trials-by",
	response_model=TermTrialsByResponse,
	summary="Split a term's clinical trials by phase, status, or sponsor",
	description=(
		"Returns the trials trials-per-year counts for one term, split into "
		"groups that never overlap and add up to them. phase keeps Phase 1/2 "
		"and Phase 2/3 as groups of their own, and trials without a phase, "
		"such as those of a device or a procedure, as No Phase. status is each "
		"trial's status on the day of the data, not the year it started. "
		"sponsor is the site's class for the lead sponsor, which puts "
		"universities, hospitals, and foundations together."
	),
	operation_id="get_clinicaltrials_term_trials_by",
	response_description="The term's trials started per year, by group.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, an unknown split, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The clinicaltrials or mesh store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {
						"detail": "Store 'clinicaltrials' is unavailable: No file at data/clinicaltrials/build/clinicaltrials.duckdb"
					},
				},
			},
		},
	},
)
def term_trials_by_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	by: Annotated[
		Literal["phase", "status", "sponsor"],
		Query(description="How to split the trials."),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count trials of terms below the term in the MeSH tree."),
	] = True,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year to count."),
	] = None,
) -> TermTrialsByResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = term_trials_by(
			database.cursor(),
			term,
			by,
			_totals(database),
			include_narrower=include_narrower,
			start_year=start_year,
			end_year=end_year,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, by=%s, start_year=%s, end_year=%s, error=%s", term, by, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermTrialsByResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		by=result.by,
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		provisional_from=result.provisional_from,
		total=result.total,
		counts=_counts(result.counts),
		groups=[
			TrialGroupModel(id=group.id, name=group.name, total=group.total, counts=_counts(group.counts))
			for group in result.groups
		],
	)


@router.get(
	"/term-treatments",
	response_model=TermTreatmentsResponse,
	summary="List the treatments tested in the most of a term's clinical trials",
	description=(
		"Returns the drugs (branch D) or techniques (branch E) tested in the "
		"most of the trials trials-per-year counts for one term, per year. They "
		"are the MeSH terms ClinicalTrials.gov matched to each trial's "
		"interventions. Many new drugs are only supplementary concepts, whose "
		"UIs start with C; they count under D. A trial of several treatments "
		"counts for each, and a treatment is not rolled up to broader terms."
	),
	operation_id="get_clinicaltrials_term_treatments",
	response_description="The term's most tested treatments, with trials started per year.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, an unknown branch, a limit out of range, or start_year after end_year.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The clinicaltrials or mesh store is not configured or could not be opened.",
			"content": {
				"application/json": {
					"example": {
						"detail": "Store 'clinicaltrials' is unavailable: No file at data/clinicaltrials/build/clinicaltrials.duckdb"
					},
				},
			},
		},
	},
)
def term_treatments_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(
			description="MeSH descriptor UI of the term.",
			examples=["D008175"],
		),
	],
	branch: Annotated[
		Literal["D", "E"],
		Query(description="D for drugs and chemicals, E for techniques and equipment."),
	] = "D",
	include_narrower: Annotated[
		bool,
		Query(description="Also count trials of terms below the term in the MeSH tree."),
	] = True,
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
		Query(ge=1, le=MAX_TREATMENTS, description="Most treatments to return."),
	] = DEFAULT_TREATMENTS,
) -> TermTreatmentsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = term_treatments(
			database.cursor(),
			term,
			_totals(database),
			branch=branch,
			include_narrower=include_narrower,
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

	return TermTreatmentsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		branch=result.branch,
		branch_name=TREATMENT_BRANCHES[result.branch],
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		provisional_from=result.provisional_from,
		total=result.total,
		with_treatment=result.with_treatment,
		counts=_counts(result.counts),
		treatments=[
			TreatmentSeriesModel(ui=item.ui, name=item.name, total=item.total, counts=_counts(item.counts))
			for item in result.treatments
		],
	)


def _totals(database):
	descriptors = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(database.cursor()))
	return database.memo(("trial_totals",), lambda: trial_totals(database.cursor(), descriptors))


def _counts(counts):
	return [YearTrialsModel(year=year, trials=trials) for year, trials in counts]
