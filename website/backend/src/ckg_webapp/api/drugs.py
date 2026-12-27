import logging
import re
from typing import Annotated

from fastapi import (
	APIRouter,
	Depends,
	HTTPException,
	Query,
)

from ..exceptions import InvalidRequestError, NotFoundError
from ..models import (
	ApprovedDrugModel,
	DrugApprovalsPerYearResponse,
	DrugTargetModel,
	FdaApprovalModel,
	NamedTermModel,
	TargetedDrugModel,
	TermDrugsResponse,
	TermTargetsResponse,
	YearDrugsModel,
)
from ..services import drug_approvals_per_year, fda_approvals, term_drugs, term_targets
from ..services.drugs import DEFAULT_DRUGS, MAX_DRUGS, STORES
from ..stores import Database
from .dependencies import get_database


logger = logging.getLogger(__name__)


router = APIRouter(
	prefix="/drugs",
	tags=["Drugs"],
)


# What the routes answer when they cannot.
RESPONSES = {
	404: {
		"description": "The term is not a MeSH descriptor.",
		"content": {"application/json": {"example": {"detail": "Not a MeSH descriptor: D999999"}}},
	},
	422: {
		"description": "No term, a malformed UI, start_year after end_year, or a limit out of range.",
		"content": {"application/json": {"example": {"detail": "start_year (2020) is after end_year (2010)"}}},
	},
	503: {
		"description": "The chembl or mesh store is not configured or could not be opened.",
		"content": {
			"application/json": {
				"example": {"detail": "Store 'chembl' is unavailable: No file at data/chembl/build/chembl.duckdb"},
			},
		},
	},
}


@router.get(
	"/term-drugs",
	response_model=TermDrugsResponse,
	summary="List the drugs approved for a MeSH term",
	description=(
		"Returns the drugs ChEMBL lists as approved for the term, or with include_narrower for one below it "
		"in the MeSH tree, latest first. Indications that rest only on clinical trials are left out. "
		"A drug's date is its first approval for any disease: the FDA's day when Drugs@FDA has the drug "
		"under one of its names, or else ChEMBL's year. Neither source says when a drug was approved for "
		"each disease."
	),
	operation_id="get_drugs_term_drugs",
	response_description="A page of the term's approved drugs.",
	responses=RESPONSES,
)
def term_drugs_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(description="MeSH descriptor UI.", examples=["D015464"]),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also list drugs for terms below the term in the MeSH tree."),
	] = True,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First approval year to list."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last approval year to list."),
	] = None,
	limit: Annotated[
		int,
		Query(ge=1, le=MAX_DRUGS, description="Most drugs to return."),
	] = DEFAULT_DRUGS,
	offset: Annotated[
		int,
		Query(ge=0, description="Drugs to skip, for the next page."),
	] = 0,
) -> TermDrugsResponse:
	_check_term(term)
	database.require(*STORES)
	approvals = _approvals(database)

	try:
		result = term_drugs(
			database.cursor(),
			term,
			approvals or {},
			include_narrower=include_narrower,
			start_year=start_year,
			end_year=end_year,
			limit=limit,
			offset=offset,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return TermDrugsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		start_year=result.start_year,
		end_year=result.end_year,
		fda_available=approvals is not None,
		total=result.total,
		undated=result.undated,
		offset=result.offset,
		drugs=[ApprovedDrugModel(**_drug(drug)) for drug in result.drugs],
	)


@router.get(
	"/approvals-per-year",
	response_model=DrugApprovalsPerYearResponse,
	summary="Name the drugs first approved each year for a MeSH term",
	description=(
		"Returns the drugs term-drugs lists for the term, by the year of each one's first approval for any "
		"disease. Years with none are left out, and so are drugs with no known year."
	),
	operation_id="get_drugs_approvals_per_year",
	response_description="The term's approved drugs by year.",
	responses=RESPONSES,
)
def approvals_per_year_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(description="MeSH descriptor UI.", examples=["D015464"]),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also count drugs for terms below the term in the MeSH tree."),
	] = True,
	start_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="First approval year to count."),
	] = None,
	end_year: Annotated[
		int | None,
		Query(ge=1000, le=9999, description="Last approval year to count."),
	] = None,
) -> DrugApprovalsPerYearResponse:
	_check_term(term)
	database.require(*STORES)
	approvals = _approvals(database)

	try:
		result = drug_approvals_per_year(
			database.cursor(),
			term,
			approvals or {},
			include_narrower=include_narrower,
			start_year=start_year,
			end_year=end_year,
		)
	except InvalidRequestError as exc:
		logger.warning("Invalid request: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=422, detail=str(exc)) from exc
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return DrugApprovalsPerYearResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		start_year=result.start_year,
		end_year=result.end_year,
		fda_available=approvals is not None,
		total=result.total,
		undated=result.undated,
		years=[YearDrugsModel(year=year, drugs=drugs) for year, drugs in result.years],
	)


@router.get(
	"/term-targets",
	response_model=TermTargetsResponse,
	summary="Find the genes that a MeSH term's approved drugs act on",
	description=(
		"Returns the drugs term-drugs lists for the term that act on a human gene, latest first, each with "
		"how it works and the genes behind that, from ChEMBL. Drugs that act on no gene's product, such as "
		"those that damage DNA, are left out. What a drug acts on is the same for every disease, so a gene "
		"here may have no part in why the drug works for the term."
	),
	operation_id="get_drugs_term_targets",
	response_description="The term's approved drugs that act on a gene.",
	responses=RESPONSES,
)
def term_targets_endpoint(
	database: Annotated[Database, Depends(get_database)],
	term: Annotated[
		str,
		Query(description="MeSH descriptor UI.", examples=["D015464"]),
	],
	include_narrower: Annotated[
		bool,
		Query(description="Also list drugs for terms below the term in the MeSH tree."),
	] = True,
) -> TermTargetsResponse:
	_check_term(term)
	database.require(*STORES)
	approvals = _approvals(database)

	try:
		result = term_targets(database.cursor(), term, approvals or {}, include_narrower=include_narrower)
	except NotFoundError as exc:
		logger.warning("Unknown term: term=%s, error=%s", term, exc)
		raise HTTPException(status_code=404, detail=str(exc)) from exc

	return TermTargetsResponse(
		term=NamedTermModel(ui=result.ui, name=result.name),
		include_narrower=result.include_narrower,
		fda_available=approvals is not None,
		total=result.total,
		drugs=[
			TargetedDrugModel(
				**_drug(item.drug),
				targets=[DrugTargetModel(mechanism=target.mechanism, genes=target.genes) for target in item.targets],
			)
			for item in result.drugs
		],
	)


def _drug(drug):
	"""The fields of an ``ApprovedDrugModel``."""
	return {
		"chembl_id": drug.chembl_id,
		"name": drug.name,
		"kind": drug.kind,
		"year": drug.year,
		"fda": drug.fda and FdaApprovalModel(date=drug.fda.day.isoformat(), appl_no=drug.fda.appl_no, brand=drug.fda.brand),
		"cancers": [NamedTermModel(ui=ui, name=name) for ui, name in drug.cancers],
	}


def _check_term(term):
	if not re.fullmatch(r"D[0-9]+", term):
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")


def _approvals(database):
	"""The FDA's first approvals, or None without the drugsfda store."""
	fda = database.statuses().get("drugsfda")

	if fda is None or not fda.available:
		return None

	return database.memo(("fda_approvals",), lambda: fda_approvals(database.cursor()))
