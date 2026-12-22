import sqlalchemy
from ormar import DatabaseConnection, OrmarConfig

from app.config import get_settings

settings = get_settings()
database = DatabaseConnection(
    settings.database_url,
    min_connections=settings.db_min_connections,
    pool_size=settings.db_pool_size,
    max_overflow=5,
)
metadata = sqlalchemy.MetaData()
base_ormar_config = OrmarConfig(
    database=database,
    metadata=metadata,
    not_null_defaults=True,
    partial_updates=True,
)
