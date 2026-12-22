from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import LiquidityPoolCreate, LiquidityPoolOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/liquidity-pools",
    tags=["liquidity-pools"],
    dependencies=[Depends(require_admin)],
)


@router.post("", response_model=LiquidityPoolOut, status_code=201)
async def create_pool(payload: LiquidityPoolCreate) -> LiquidityPoolOut:
    return await network_service.create_pool(payload)


@router.get("", response_model=Page[LiquidityPoolOut])
async def list_pools(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[LiquidityPoolOut]:
    return await network_service.list_pools(limit, offset)
