# Architecture — Milestone 1

NusantaraPay is a synthetic correspondent-network administration and, in later milestones, route-recommendation engine. Milestone 1 implements the administration API and PostgreSQL schema.

```mermaid
flowchart LR
  Swagger[Swagger / OpenAPI] --> API[FastAPI admin API]
  API --> Service[Network application service]
  Service --> Domain[Domain validation]
  Service --> Ormar[Ormar models]
  Ormar --> PG[(PostgreSQL)]
```

Business validation lives in `app/domain`. Persistence uses Ormar. Alembic owns the schema. The API does not create tables at startup.
