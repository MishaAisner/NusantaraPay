from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "local"
    demo_mode: bool = True
    database_url: str = (
        "postgresql+asyncpg://nusantara:nusantara_local@localhost:5435/nusantarapay"
    )
    alembic_database_url: str = (
        "postgresql+psycopg://nusantara:nusantara_local@localhost:5435/nusantarapay"
    )
    admin_api_key: str = ""
    db_pool_size: int = 10
    db_min_connections: int = 1


@lru_cache
def get_settings() -> Settings:
    return Settings()
