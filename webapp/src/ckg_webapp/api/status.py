from typing import Annotated

from fastapi import (
	APIRouter,
	Depends,
)

from ..models import (
	GetStatusResponse,
	StoreStatusModel,
)
from ..services import get_status
from ..stores import Database
from .dependencies import get_database


router = APIRouter(
	prefix="/status",
	tags=["Status"],
)


@router.get(
	"",
	response_model=GetStatusResponse,
	summary="Show which data stores are loaded",
	description=(
		"Returns every store named in the config file, whether it could be "
		"opened, and the database_info its source wrote. ready is true only "
		"when every store is available."
	),
	operation_id="get_status",
	response_description="The configured stores and their state.",
)
def get_status_endpoint(
	database: Annotated[Database, Depends(get_database)],
) -> GetStatusResponse:
	version, ready, statuses = get_status(database)

	return GetStatusResponse(
		version=version,
		ready=ready,
		stores=[
			StoreStatusModel(
				name=status.name,
				kind=status.kind,
				location=status.location,
				available=status.available,
				error=status.error,
				info=status.info,
			)
			for status in statuses
		],
	)
