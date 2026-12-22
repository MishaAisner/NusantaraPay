from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import BankCreate, BankOut, BankUpdate, Page
from app.application import network_service

router = APIRouter(prefix="/api/v1/banks", tags=["banks"], dependencies=[Depends(require_admin)])


@router.post("", response_model=BankOut, status_code=201)
async def create_bank(payload: BankCreate) -> BankOut:
    return await network_service.create_bank(payload)


@router.get("", response_model=Page[BankOut])
async def list_banks(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[BankOut]:
    return await network_service.list_banks(limit, offset)


@router.patch("/{bank_id}", response_model=BankOut)
async def update_bank(bank_id: UUID, payload: BankUpdate) -> BankOut:
    return await network_service.update_bank(bank_id, payload)
