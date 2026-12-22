# Implementation plan

## Repository assessment

The repository contained only `README.md`, `LICENSE`, `.gitignore` and a local `.idea/` folder. There was no application code. Work for Milestone 1 is on `feature/m1-foundation-postgresql`.

## Milestone scope

Milestone 1 delivers the foundation only:

- FastAPI application with Ormar `DatabaseConnection` lifecycle
- PostgreSQL schema for network administration tables
- Alembic migrations as the schema authority
- Swagger CRUD for banks, currencies, nodes, correspondent links, terms, quotes, pools and liquidity observations
- Docker Compose for API, migrations and PostgreSQL
- Integration and API tests against real PostgreSQL

Routing, snapshots, ML, Locust and Kubernetes stay in later milestones.

## Planned file tree for M1

```text
app/
  main.py
  config.py
  errors.py
  api/v1/
  domain/network.py
  application/network_service.py
  infrastructure/db/
migrations/versions/
tests/unit|integration|e2e/
docs/
Dockerfile
compose.yaml
alembic.ini
pyproject.toml
requirements.lock
.env.example
README.md
```

## Dependency choices

| Package | Pin | Reason |
|---|---|---|
| Python | 3.12 | Specification |
| ormar | 0.31.0 | Current release; uses `DatabaseConnection` and async SQLAlchemy |
| asyncpg | 0.32.0 | Compatible with `ormar[postgresql]` (`asyncpg<0.33`) |
| fastapi | 0.168.4 | Current API framework |
| pydantic | 2.14.4 | Within Ormar constraint `pydantic<2.15` |
| sqlalchemy | 2.1.10 | Required by Ormar internals and Alembic; not used as an ORM |
| alembic | 1.20.1 | Schema migrations |
| PostgreSQL image | 16.9 | Stable pinned major |

SQLAlchemy Core is used only by Ormar, Alembic and explicit constraint SQL. Application models are Ormar models.

## Trade-offs

- Local Compose publishes PostgreSQL on `127.0.0.1:5435` so host-side tests can run. The database is not published on all interfaces.
- Local demo mode leaves admin endpoints open. Setting `ADMIN_API_KEY` enables the API-key boundary.
- Routing tables are not created in M1. They belong to Milestone 2.
