import logging
import re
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
	CancerTermTrialsModel,
	CancerTermTrialsResponse,
	NamedTermModel,
	TermCountriesResponse,
	TermResultsResponse,
	TermTreatmentsResponse,
	TermTrialsByResponse,
	TermTrialsListResponse,
	TermTrialsModel,
	TreatmentSeriesModel,
	TrialCountryModel,
	TrialDateModel,
	TrialGrantModel,
	TrialGroupModel,
	TrialPaperModel,
	TrialResponse,
	TrialsPerYearResponse,
	TrialSummaryModel,
	TrialTreatmentModel,
	YearTrialsModel,
)
from ..services import (
	cancer_term_trials,
	term_countries,
	term_results,
	term_treatments,
	term_trial_years,
	term_trials,
	term_trials_by,
	term_year_counts,
	trial,
	trial_totals,
	trials_per_year,
	yearly_totals,
)
from ..services.landscape import default_periods
from ..services.pubmed import MAX_TERMS
from ..services.reporter import cancer_descriptors
from ..services.trial_records import DEFAULT_TRIAL_PAPERS, DEFAULT_TRIALS, MAX_TRIAL_PAPERS, MAX_TRIALS
from ..services.trials import (
	DEFAULT_COUNTRIES,
	DEFAULT_MIN_PAPERS,
	DEFAULT_TREATMENTS,
	MAX_COUNTRIES,
	MAX_TREATMENTS,
	SPLITS,
	STORES,
	TREATMENT_BRANCHES,
)
from ..stores import Database
from .dependencies import get_database


logger = logging.getLogger(__name__)

# The groups a list of trials can be filtered to: the ones term-trials-by counts.
Phase = Literal[*SPLITS["phase"][1]]
Status = Literal[*SPLITS["status"][1]]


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


@router.get(
	"/term-countries",
	response_model=TermCountriesResponse,
	summary="List the countries with the most of a term's clinical trials",
	description=(
		"Returns the countries with a site in the most of the trials "
		"trials-per-year counts for one term, per year. A trial with sites in "
		"several countries counts once for each, so countries add up to more "
		"than the trials. A trial that lists no site, such as one withdrawn "
		"before it opened, counts only in the total."
	),
	operation_id="get_clinicaltrials_term_countries",
	response_description="The countries with the most of the term's trials, with trials started per year.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, a limit out of range, or start_year after end_year.",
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
def term_countries_endpoint(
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
		Query(ge=1, le=MAX_COUNTRIES, description="Most countries to return."),
	] = DEFAULT_COUNTRIES,
) -> TermCountriesResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = term_countries(
			database.cursor(),
			term,
			_totals(database),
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

	return TermCountriesResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		start_year=result.start_year,
		end_year=result.end_year,
		include_narrower=result.include_narrower,
		provisional_from=result.provisional_from,
		total=result.total,
		with_country=result.with_country,
		several_countries=result.several_countries,
		counts=_counts(result.counts),
		countries=[
			TrialCountryModel(name=item.name, total=item.total, counts=_counts(item.counts))
			for item in result.countries
		],
		other_countries=result.other_countries,
	)


@router.get(
	"/term-results",
	response_model=TermResultsResponse,
	summary="Count a term's finished clinical trials by whether they reported results",
	description=(
		"Returns the term's finished trials, completed or terminated, by "
		"whether their results are posted on ClinicalTrials.gov and whether a "
		"paper reports or names the trial. Years are when each trial finished "
		"(its primary completion), not when it started, and finished trials "
		"with no such date are left out. A paper the site found by the trial's "
		"ID counts too, and may not report its results."
	),
	operation_id="get_clinicaltrials_term_results",
	response_description="The term's finished trials per year, by whether results were reported.",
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
def term_results_endpoint(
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
		Query(description="Also count trials of terms below the term in the MeSH tree."),
	] = True,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year a trial finished."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year a trial finished."),
	] = None,
) -> TermResultsResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = term_results(
			database.cursor(),
			term,
			_totals(database),
			include_narrower=include_narrower,
			start_year=start_year,
			end_year=end_year,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermResultsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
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
	"/term-trials",
	response_model=TermTrialsListResponse,
	summary="List a term's clinical trials",
	description=(
		"Returns one page of the trials trials-per-year counts for one term, "
		"latest start first: title, phase, status, start, lead sponsor, and "
		"enrollment. phase and status keep only the trials in that group of "
		"term-trials-by."
	),
	operation_id="get_clinicaltrials_term_trials",
	response_description="A page of the term's trials.",
	responses={
		404: {
			"description": "The term is not a MeSH descriptor.",
			"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
		},
		422: {
			"description": "A malformed UI, an unknown phase or status, a limit or offset out of range, or start_year after end_year.",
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
def term_trials_endpoint(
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
		Query(description="Also list trials of terms below the term in the MeSH tree."),
	] = True,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First start year to list."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last start year to list."),
	] = None,
	phase: Annotated[
		Phase | None,
		Query(description="List only trials in this phase. none is trials without one, such as of a device."),
	] = None,
	status: Annotated[
		Status | None,
		Query(description="List only trials with this status on the day of the data."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_TRIALS, description="Most trials to return."),
	] = DEFAULT_TRIALS,
	offset: Annotated[
		int,
		Query(ge=0, description="Trials to skip, for the next page."),
	] = 0,
) -> TermTrialsListResponse:
	if not term.startswith("D") or not term[1:].isdigit():
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)

	try:
		result = term_trials(
			database.cursor(),
			term,
			include_narrower=include_narrower,
			start_year=start_year,
			end_year=end_year,
			phase=phase,
			status=status,
			limit=limit,
			offset=offset,
		)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, start_year=%s, end_year=%s, error=%s", term, start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return TermTrialsListResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		start_year=result.start_year,
		end_year=result.end_year,
		phase=result.phase,
		status=result.status,
		total=result.total,
		offset=result.offset,
		trials=[
			TrialSummaryModel(
				nct_id=item.nct_id,
				title=item.title,
				phase=item.phase,
				status=item.status,
				start=trial_date(item.start),
				sponsor=item.sponsor,
				enrollment=item.enrollment,
				enrollment_estimated=item.enrollment_estimated,
				has_results=item.has_results,
			)
			for item in result.trials
		],
	)


@router.get(
	"/trials/{nct_id}",
	response_model=TrialResponse,
	summary="Describe one clinical trial, with its treatments, papers, and grants",
	description=(
		"Returns one trial by NCT ID, of any study type; an older or duplicate "
		"ID leads to the trial it became. Papers are those the sponsor lists as "
		"reporting results and those whose PubMed records name the trial, not "
		"the ones cited as background. They have a year and journal when the "
		"PubMed store has them, and grants a title when the RePORTER store has "
		"the project; the route works without either store."
	),
	operation_id="get_clinicaltrials_trial",
	response_description="The trial, with a page of its papers.",
	responses={
		404: {
			"description": "The ClinicalTrials.gov store has no such trial.",
			"content": {"application/json": {"example": {"detail": "Not a trial in the ClinicalTrials.gov store: NCT99999999"}}},
		},
		422: {
			"description": "A malformed NCT ID, or a limit or offset out of range.",
			"content": {"application/json": {"example": {"detail": "Not an NCT ID: 'lung'"}}},
		},
		503: {
			"description": "The clinicaltrials store is not configured or could not be opened.",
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
def trial_endpoint(
	database: Annotated[Database, Depends(get_database)],
	nct_id: Annotated[
		str,
		Path(description="The trial's NCT ID.", examples=["NCT02220894"]),
	],
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_TRIAL_PAPERS, description="Most papers to return."),
	] = DEFAULT_TRIAL_PAPERS,
	offset: Annotated[
		int,
		Query(ge=0, description="Papers to skip, for the next page."),
	] = 0,
) -> TrialResponse:
	nct_id = nct_id.upper()

	if not re.fullmatch(r"NCT[0-9]{8}", nct_id):
		raise HTTPException(status_code=422, detail=f"Not an NCT ID: {nct_id!r}")

	database.require("clinicaltrials")
	open_stores = {name for name, status in database.statuses().items() if status.available}

	try:
		result = trial(
			database.cursor(),
			nct_id,
			pubmed="pubmed" in open_stores,
			reporter="reporter" in open_stores,
			limit=limit,
			offset=offset,
		)
	except NotFoundError as exc:
		logger.warning("Unknown trial: nct_id=%s, error=%s", nct_id, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return TrialResponse(
		nct_id=result.nct_id,
		title=result.title,
		official_title=result.official_title,
		acronym=result.acronym,
		study_type=result.study_type,
		phase=result.phase,
		purpose=result.purpose,
		status=result.status,
		why_stopped=result.why_stopped,
		start=trial_date(result.start),
		primary_completion=trial_date(result.primary_completion),
		completion=trial_date(result.completion),
		sponsor=result.sponsor,
		collaborators=result.collaborators,
		enrollment=result.enrollment,
		enrollment_estimated=result.enrollment_estimated,
		conditions=result.conditions,
		countries=result.countries,
		sites=result.sites,
		has_results=result.has_results,
		treatments=[TrialTreatmentModel(type=item.type, name=item.name) for item in result.treatments],
		grants=[
			TrialGrantModel(
				grant_id=item.grant_id,
				agency=item.agency,
				core_project_num=item.core_project_num,
				in_reporter=item.in_reporter,
				title=item.title,
			)
			for item in result.grants
		],
		papers_total=result.papers_total,
		offset=result.offset,
		papers=[
			TrialPaperModel(pmid=item.pmid, reports_results=item.reports_results, year=item.year, journal=item.journal)
			for item in result.papers
		],
	)


@router.get(
	"/cancer-term-trials",
	response_model=CancerTermTrialsResponse,
	summary="Count every cancer term's papers and trials over a span of years",
	description=(
		"Returns every cancer term under C04 with its papers and the interventional trials started on it "
		"over the years, narrower terms included, with all cancer papers and trials to compare with. "
		"Papers count as in term-growth, and trials as in trials-per-year. Terms with enough papers are "
		"listed even when they have no trials. Without start_year and end_year, the years are "
		"term-growth's default recent period."
	),
	operation_id="get_clinicaltrials_cancer_term_trials",
	response_description="Every cancer term's papers and trials.",
	responses={
		422: {
			"description": "start_year after end_year, only one of them, or min_papers out of range.",
			"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
		},
		503: {
			"description": "The pubmed, mesh, or clinicaltrials store is not configured or could not be opened.",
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
def cancer_term_trials_endpoint(
	database: Annotated[Database, Depends(get_database)],
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First year of papers and of trial starts."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last year of papers and of trial starts."),
	] = None,
	min_papers: Annotated[
		int,
		Query(ge=1, le=1_000_000, description="The fewest papers a term needs to be listed."),
	] = DEFAULT_MIN_PAPERS,
) -> CancerTermTrialsResponse:
	if (start_year is None) != (end_year is None):
		raise HTTPException(status_code=422, detail="Give both start_year and end_year, or neither")

	database.require("pubmed", *STORES)
	paper_totals = database.memo(("pubmed.yearly_totals", False), lambda: yearly_totals(database.cursor(), major_only=False))

	if start_year is None:
		if not paper_totals:
			raise HTTPException(status_code=422, detail="There are no papers to take the default years from")

		start_year, end_year = default_periods(paper_totals[-1].year)[1]

	try:
		result = cancer_term_trials(
			database.memo(("landscape.term_year_counts", False), lambda: term_year_counts(database.cursor(), major_only=False)),
			database.memo(("term_trial_years",), lambda: term_trial_years(database.cursor())),
			paper_totals,
			_totals(database),
			start_year=start_year,
			end_year=end_year,
			min_papers=min_papers,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: start_year=%s, end_year=%s, error=%s", start_year, end_year, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc

	return CancerTermTrialsResponse(
		start_year=result.start_year,
		end_year=result.end_year,
		min_papers=result.min_papers,
		provisional_from=result.provisional_from,
		papers=result.papers,
		trials=result.trials,
		terms=[
			CancerTermTrialsModel(ui=term.ui, name=term.name, tree_numbers=term.tree_numbers, papers=term.papers, trials=term.trials)
			for term in result.terms
		],
		excluded=result.excluded,
	)


def trial_date(value):
	if value is None:
		return None

	return TrialDateModel(date=value.day.strftime("%Y-%m" if value.month_only else "%Y-%m-%d"), estimated=value.estimated)


def _totals(database):
	descriptors = database.memo(("cancer_descriptors",), lambda: cancer_descriptors(database.cursor()))
	return database.memo(("trial_totals",), lambda: trial_totals(database.cursor(), descriptors))


def _counts(counts):
	return [YearTrialsModel(year=year, trials=trials) for year, trials in counts]
