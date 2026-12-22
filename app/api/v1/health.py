from fastapi import APIRouter

from app.application.network_service import ping_database

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready() -> dict[str, str]:
    await ping_database()
    return {"status": "ok"}
