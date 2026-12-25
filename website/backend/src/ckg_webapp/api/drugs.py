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
	FdaApprovalModel,
	NamedTermModel,
	TermDrugsResponse,
)
from ..services import fda_approvals, term_drugs
from ..services.drugs import DEFAULT_DRUGS, MAX_DRUGS, STORES
from ..stores import Database
from .dependencies import get_database


logger = logging.getLogger(__name__)


router = APIRouter(
	prefix="/drugs",
	tags=["Drugs"],
)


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
	responses={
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
	},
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
	if not re.fullmatch(r"D[0-9]+", term):
		raise HTTPException(status_code=422, detail=f"Not a MeSH descriptor UI: {term!r}")

	database.require(*STORES)
	fda = database.statuses().get("drugsfda")
	fda_available = fda is not None and fda.available
	approvals = database.memo(("fda_approvals",), lambda: fda_approvals(database.cursor())) if fda_available else {}

	try:
		result = term_drugs(
			database.cursor(),
			term,
			approvals,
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
		fda_available=fda_available,
		total=result.total,
		undated=result.undated,
		offset=result.offset,
		drugs=[
			ApprovedDrugModel(
				chembl_id=drug.chembl_id,
				name=drug.name,
				kind=drug.kind,
				year=drug.year,
				fda=drug.fda and FdaApprovalModel(date=drug.fda.day.isoformat(), appl_no=drug.fda.appl_no, brand=drug.fda.brand),
				cancers=[NamedTermModel(ui=ui, name=name) for ui, name in drug.cancers],
			)
			for drug in result.drugs
		],
	)
