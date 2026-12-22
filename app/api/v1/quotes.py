from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import FxQuoteCreate, FxQuoteOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/fx-quotes", tags=["fx-quotes"], dependencies=[Depends(require_admin)]
)


@router.post("", response_model=FxQuoteOut, status_code=201)
async def create_quote(payload: FxQuoteCreate) -> FxQuoteOut:
    return await network_service.create_quote(payload)


@router.get("", response_model=Page[FxQuoteOut])
async def list_quotes(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[FxQuoteOut]:
    return await network_service.list_quotes(limit, offset)
