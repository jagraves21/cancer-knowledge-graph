import logging
from typing import Annotated

from fastapi import (
	APIRouter,
	Depends,
	HTTPException,
	Query,
)

from ..exceptions import InvalidRequestError
from ..models import (
	DollarsPerYearResponse,
	InstituteSeriesModel,
	YearAwardsModel,
	YearDollarsModel,
)
from ..services import dollars_per_year
from ..services.reporter import DEFAULT_INSTITUTES, MAX_INSTITUTES, STORES
from ..stores import Database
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
