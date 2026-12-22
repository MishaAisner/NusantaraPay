from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import BankNodeCreate, BankNodeOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/bank-nodes", tags=["bank-nodes"], dependencies=[Depends(require_admin)]
)


@router.post("", response_model=BankNodeOut, status_code=201)
async def create_node(payload: BankNodeCreate) -> BankNodeOut:
    return await network_service.create_node(payload)


@router.get("", response_model=Page[BankNodeOut])
async def list_nodes(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[BankNodeOut]:
    return await network_service.list_nodes(limit, offset)
