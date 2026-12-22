from fastapi import Header

from app.config import get_settings
from app.errors import AppError


async def require_admin(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    settings = get_settings()
    if settings.demo_mode and not settings.admin_api_key:
        return
    if not settings.admin_api_key:
        raise AppError(503, "AUTH_NOT_CONFIGURED", "Admin API key is not configured")
    if x_api_key != settings.admin_api_key:
        raise AppError(401, "UNAUTHENTICATED", "Valid X-API-Key is required")
