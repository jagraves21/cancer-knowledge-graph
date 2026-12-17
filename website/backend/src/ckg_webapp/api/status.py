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
	summary="Show which data stores are up",
	description="Returns every store named in the config file and whether it could be opened.",
	operation_id="get_status",
	response_description="The configured stores and their state.",
)
def get_status_endpoint(
	database: Annotated[Database, Depends(get_database)],
) -> GetStatusResponse:
	return GetStatusResponse(
		stores=[StoreStatusModel(name=status.name, available=status.available) for status in get_status(database)],
	)
