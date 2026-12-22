from fastapi import APIRouter, Depends, Query

from app.api.deps import require_admin
from app.api.schemas import CorrespondentLinkCreate, CorrespondentLinkOut, Page
from app.application import network_service

router = APIRouter(
    prefix="/api/v1/correspondent-links",
    tags=["correspondent-links"],
    dependencies=[Depends(require_admin)],
)


@router.post("", response_model=CorrespondentLinkOut, status_code=201)
async def create_link(payload: CorrespondentLinkCreate) -> CorrespondentLinkOut:
    return await network_service.create_link(payload)


@router.get("", response_model=Page[CorrespondentLinkOut])
async def list_links(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> Page[CorrespondentLinkOut]:
    return await network_service.list_links(limit, offset)
