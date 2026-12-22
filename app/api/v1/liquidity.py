from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import LiquidityObservationCreate, LiquidityObservationOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/liquidity", tags=["liquidity"], dependencies=[Depends(require_admin)]
)


@router.post("", response_model=LiquidityObservationOut, status_code=201)
async def create_observation(payload: LiquidityObservationCreate) -> LiquidityObservationOut:
    return await network_service.create_observation(payload)


@router.get("", response_model=Page[LiquidityObservationOut])
async def list_observations(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[LiquidityObservationOut]:
    return await network_service.list_observations(limit, offset)
