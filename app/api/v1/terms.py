from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import EdgeTermCreate, EdgeTermOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/edge-terms", tags=["edge-terms"], dependencies=[Depends(require_admin)]
)


@router.post("", response_model=EdgeTermOut, status_code=201)
async def create_term(payload: EdgeTermCreate) -> EdgeTermOut:
    return await network_service.create_term(payload)


@router.get("", response_model=Page[EdgeTermOut])
async def list_terms(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[EdgeTermOut]:
    return await network_service.list_terms(limit, offset)
