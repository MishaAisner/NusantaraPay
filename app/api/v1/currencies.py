from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import CurrencyCreate, CurrencyOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/currencies", tags=["currencies"], dependencies=[Depends(require_admin)]
)


@router.post("", response_model=CurrencyOut, status_code=201)
async def create_currency(payload: CurrencyCreate) -> CurrencyOut:
    return await network_service.create_currency(payload)


@router.get("", response_model=Page[CurrencyOut])
async def list_currencies(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[CurrencyOut]:
    return await network_service.list_currencies(limit, offset)
