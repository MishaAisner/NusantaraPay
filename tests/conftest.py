import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://nusantara:nusantara_local@localhost:5435/nusantarapay",
)
os.environ.setdefault(
    "ALEMBIC_DATABASE_URL",
    "postgresql+psycopg://nusantara:nusantara_local@localhost:5435/nusantarapay",
)
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("ADMIN_API_KEY", "")

from app.config import get_settings
from app.infrastructure.db.connection import database
from app.main import create_app

get_settings.cache_clear()


@pytest.fixture
async def db() -> AsyncIterator[None]:
    if not database.is_connected:
        await database.connect()
    yield
    if database.is_connected:
        await database.disconnect()


@pytest.fixture
async def client(db: None) -> AsyncIterator[AsyncClient]:
    application = create_app()
    transport = ASGITransport(app=application)
    async with application.router.lifespan_context(application):
        async with AsyncClient(transport=transport, base_url="http://test") as async_client:
            yield async_client
