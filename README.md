# NusantaraPay

**Synthetic portfolio system.** NusantaraPay is designed to recommend correspondent payment routes. Payment execution, fund holding, liquidity reservation, and live bank connectivity are outside the product boundary.

NusantaraPay is an AI-powered cross-border payment routing and optimization engine for correspondent corridors between Europe and Southeast Asia. The completed design combines a versioned banking network, exact financial arithmetic, constrained graph search, and machine-learned duration and success estimates.

The repository currently implements **Milestone 1**: the PostgreSQL network model and the Swagger administration API. Routing, replay, simulation, machine learning, metrics, and CI are specified. They are not implemented yet. This README describes the intended system and the code that actually exists.

| Reader | What this document provides |
|---|---|
| CTOs and engineering managers | The commercial problem, expected value, and the limits of a recommendation engine |
| Principal engineers and solution architects | Data model, consistency, search complexity, and the trade-offs behind PostgreSQL, Ormar, and a modular monolith |
| Fintech technical reviewers | Bank-currency nodes, TRANSFER versus FX hops, fees, quotes, liquidity, and reproducibility |

## Contents

1. [Project Overview](#1-project-overview)
2. [Business Problem](#2-business-problem)
3. [Business Value](#3-business-value)
4. [System Architecture](#4-system-architecture)
5. [Database Architecture](#5-database-architecture)
6. [Financial Domain Modelling](#6-financial-domain-modelling)
7. [Routing Optimization Algorithm](#7-routing-optimization-algorithm)
8. [Artificial Intelligence and Machine Learning](#8-artificial-intelligence-and-machine-learning)
9. [Architectural Design Decisions and Trade-offs](#9-architectural-design-decisions-and-trade-offs)
10. [Performance and Scalability](#10-performance-and-scalability)
11. [Reliability and Operational Excellence](#11-reliability-and-operational-excellence)
12. [Interactive API Demonstration](#12-interactive-api-demonstration)
13. [Technology Stack](#13-technology-stack)
14. [Testing Strategy](#14-testing-strategy)
15. [Quick Start](#15-quick-start)
16. [Roadmap and Known Limitations](#16-roadmap-and-known-limitations)
17. [References](#17-references)

---

## 1. Project Overview

International payments rarely move from the ordering bank to the beneficiary bank in one hop. A EUR payment originating in Germany and paying out in Indonesian rupiah typically traverses correspondent accounts, nostro and vostro liquidity, an FX conversion, and one or more intermediary institutions. Each hop has a fee schedule, amount limits, an expected duration, an estimated success probability, and a liquidity constraint.

NusantaraPay treats that problem as a **route recommendation** problem. Given a source node, a target node, an amount, and service constraints, the completed system is intended to:

1. Read a consistent snapshot of the synthetic correspondent network.
2. Enumerate feasible directed routes through intermediary banks and currency conversions.
3. Rank those routes by economic cost, latency, reliability, or a balanced objective.
4. Persist the decision so it can be inspected and replayed after market conditions change.

Treasury, payments operations, and correspondent-banking desks need a transparent answer to questions such as: which corridor is cheaper after FX and fees; which corridor is faster; which corridor is more likely to complete; and what happens if a quote expires or a liquidity pool is reduced. A routing engine that answers those questions from reproducible inputs is more useful than a static SSI table or a shortest-path heuristic.

The technical value of the project is the combination of:

- a normalized PostgreSQL model of banks, currency nodes, directed edges, versioned terms, quotes, and liquidity;
- financial calculations that keep money in integer minor units and `Decimal` rates;
- a search algorithm that remains valid for amount-dependent fees, FX conversion, and shared liquidity;
- a prediction layer that may improve duration and success estimates while leaving hard constraints under deterministic control.

Milestone 1 establishes the authoritative network that later routing depends on. Route optimization is only as trustworthy as the versioned, constraint-enforced network underneath it.

---

## 2. Business Problem

Correspondent banking is a graph of bilateral relationships. Several properties make route selection difficult.

**Multiple intermediary banks.** The ordering institution may lack the destination currency, or may lack a direct account with the beneficiary bank. Funds then move through one or more correspondents. Each extra hop adds operational risk and usually adds cost or delay.

**Complex correspondent relationships.** A relationship is directional and product-specific. Bank A may pay EUR to Bank B while Bank B cannot pay EUR back to Bank A on the same terms. Parallel channels can exist for the same node pair.

**Transaction fees and FX spreads.** A route can look cheap on headline transfer fees and still be expensive after conversion. Fees may be fixed, proportional, or both. Comparing raw fees across EUR and IDR is meaningless; economic cost has to be expressed in one reference currency.

**Liquidity constraints.** A correspondent can accept an instruction only if the relevant currency pool can support the output amount. Liquidity is an observed balance. Two independent calculations can recommend the same pool.

**Unpredictable settlement times.** Contractual ETAs are estimates. Congestion, cut-off times, and operational exceptions change realized duration. A cheaper route that misses a beneficiary deadline fails the business objective.

**Bank and corridor availability.** Banks can be deactivated. Edges can be disabled. Quotes expire. A route that was feasible an hour ago may be infeasible now.

**Cost, speed, and reliability trade off against each other.** The cheapest route is often slower. The most reliable route may consume scarce liquidity or pay a higher FX fee. Operations teams need alternatives and an explanation of the binding constraints.

The optimal payment route can be longer than the route with the fewest hops. A two-hop path can lose to a three-hop path if the short path has a worse FX rate, a binding liquidity limit, or a lower completion probability. Hop count is a constraint. It is a weak proxy for cost, speed, or reliability.

---

## 3. Business Value

If the later milestones are completed as specified, a financial institution could use NusantaraPay-style reasoning to:

- reduce expected processing cost by ranking routes on reference-based economic cost;
- compare correspondent corridors before an instruction is released;
- see when liquidity, quote age, or amount limits make a previously preferred corridor infeasible;
- present operations staff with cost, ETA, reliability, and hop-level provenance;
- replay a historical recommendation after fees or quotes have changed.

These are **expected benefits of the target design**. They are experimentally undemonstrated. The current repository does not compute routes, measure cost savings, or observe real settlement outcomes.

Milestone 1 demonstrates a narrower and concrete result: a developer can configure a synthetic correspondent network through Swagger, and PostgreSQL rejects illegal TRANSFER and FX edges, overlapping fee terms, and other integrity violations.

---

## 4. System Architecture

### 4.1 Target architecture

The specification calls for a modular monolith. Administration writes the network. Routing reads a snapshot, searches in memory, and persists the decision. Machine learning may supply duration and success estimates. PostgreSQL remains the system of record.

```mermaid
flowchart TD
  Swagger[Swagger / OpenAPI] --> Admin[Network Administration API]
  Swagger --> RoutingAPI[Routing API - planned M2]
  Admin --> NetworkSvc[Network application service]
  NetworkSvc --> Domain[Domain validation]
  NetworkSvc --> Ormar[Ormar models]
  Ormar --> PG[(PostgreSQL)]
  RoutingAPI --> Orchestrator[Routing Orchestrator - planned M2]
  Orchestrator --> Snapshot[Graph Builder / snapshot - planned M2]
  Snapshot --> PG
  Snapshot --> Graph[In-memory directed currency graph - planned M2]
  Snapshot --> Predict[ML Prediction Engine - planned M3]
  Graph --> Solver[Route Optimization Engine - planned M2]
  Predict --> Solver
  Solver --> Audit[Persist run, candidates, hops - planned M2]
  Audit --> PG
  APIHealth[Health endpoints] --> PG
  Obs[Prometheus / Grafana - planned M4] -.-> APIHealth
```

### 4.2 Component responsibilities

| Component | Status | Responsibility |
|---|---|---|
| Swagger / OpenAPI | Implemented | Interactive administration of the synthetic network |
| FastAPI application | Implemented | HTTP lifecycle, validation, error mapping, Ormar connection management |
| Network Administration API | Implemented | Banks, currencies, nodes, links, terms, quotes, pools, observations |
| Domain validation | Implemented | BIC, currency, country, edge-kind, term, quote, and liquidity rules |
| Ormar persistence | Implemented | Async CRUD against PostgreSQL |
| Routing Orchestrator | Planned M2 | Accept optimize and replay requests, enforce idempotency, persist runs |
| Graph Builder | Planned M2 | REPEATABLE READ snapshot, canonical payload, SHA-256 hash |
| Route Optimization Engine | Planned M2 | Bounded loopless search, ranking, Pareto alternatives, explanations |
| ML Prediction Engine | Planned M3 | Duration and success estimates with deterministic fallback |
| Observability stack | Planned M4 | Prometheus metrics, optional Grafana, structured operational signals |

### 4.3 Implemented administration endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` / `GET` | `/api/v1/banks` | Create and list banks |
| `PATCH` | `/api/v1/banks/{id}` | Update bank name or active flag |
| `POST` / `GET` | `/api/v1/currencies` | Create and list currencies |
| `POST` / `GET` | `/api/v1/bank-nodes` | Create and list bank-currency nodes |
| `POST` / `GET` | `/api/v1/correspondent-links` | Create and list directed TRANSFER or FX links |
| `POST` / `GET` | `/api/v1/edge-terms` | Append and list versioned commercial terms |
| `POST` / `GET` | `/api/v1/fx-quotes` | Publish and list FX quotes |
| `POST` / `GET` | `/api/v1/liquidity-pools` | Create and list destination liquidity pools |
| `POST` / `GET` | `/api/v1/liquidity` | Publish and list liquidity observations |
| `GET` | `/health/live` | Process liveness |
| `GET` | `/health/ready` | Database readiness |

List endpoints accept `limit` (1–200, default 50) and `offset`. Planned Milestone 2 endpoints are `/api/v1/routes/optimize`, `/api/v1/routes/{id}`, and `/api/v1/routes/{id}/replay`. They are absent from the current OpenAPI document.

### 4.4 Request lifecycle

**Implemented administration write**

1. Swagger or an HTTP client calls a tagged `/api/v1` endpoint.
2. FastAPI validates the payload. Invalid shapes return HTTP 422.
3. Local demo mode with an empty `ADMIN_API_KEY` leaves administration endpoints open. When a key is configured, `X-API-Key` must match. If demo mode is off and no key is configured, the API returns HTTP 503 `AUTH_NOT_CONFIGURED`.
4. The application service applies domain rules, then writes through Ormar.
5. PostgreSQL enforces foreign keys, uniqueness, check constraints, exclusion ranges, and triggers.
6. The API returns an explicit response model.

**Planned routing read**

1. The client submits source node, target node, amount, strategy, and constraints.
2. The orchestrator opens a REPEATABLE READ transaction and bulk-reads the network.
3. The snapshot is canonicalized, hashed, and stored.
4. CPU-bound search runs off the event loop against the immutable snapshot.
5. Candidates, hops, and explanations are persisted atomically.
6. Replay later uses the stored snapshot rather than current quotes or liquidity.

Milestone 1 implements the write path and health checks.

---

## 5. Database Architecture

PostgreSQL 16.9 is the only authoritative store. The current schema is the Milestone 1 network. Routing, snapshot, model, and outcome tables are planned for later milestones and are absent from `migrations/versions/0001_m1_network.py`.

### 5.1 Actual ER diagram

```mermaid
erDiagram
  BANKS ||--o{ BANK_NODES : owns
  CURRENCIES ||--o{ BANK_NODES : denominates
  BANK_NODES ||--o{ EDGES : starts
  BANK_NODES ||--o{ EDGES : ends
  BANK_NODES ||--o{ LIQUIDITY_POOLS : holds
  EDGES ||--o{ EDGE_TERMS : versions
  EDGES ||--o{ FX_QUOTES : quotes
  LIQUIDITY_POOLS o|--o{ EDGE_TERMS : constrains
  LIQUIDITY_POOLS ||--o{ LIQUIDITY_OBSERVATIONS : history

  BANKS {
    char id PK
    varchar bic UK
    text name
    char country_code
    boolean is_active
    timestamptz created_at
    timestamptz updated_at
  }
  CURRENCIES {
    char code PK
    smallint minor_unit
  }
  BANK_NODES {
    bigint id PK
    char bank_id FK
    char currency_code FK
  }
  EDGES {
    bigint id PK
    bigint from_node_id FK
    bigint to_node_id FK
    text kind
    text channel
    timestamptz created_at
  }
  LIQUIDITY_POOLS {
    bigint id PK
    bigint node_id FK
    text account_ref
  }
  EDGE_TERMS {
    bigint id PK
    bigint edge_id FK
    bigint pool_id FK
    timestamptz valid_from
    timestamptz valid_to
    bigint fee_minor
    int fee_bps
    bigint min_minor
    bigint max_minor
    int base_eta_seconds
    numeric base_success_probability
    boolean is_enabled
  }
  FX_QUOTES {
    bigint id PK
    bigint edge_id FK
    numeric rate
    timestamptz as_of
    timestamptz expires_at
    text source_ref
  }
  LIQUIDITY_OBSERVATIONS {
    bigint id PK
    bigint pool_id FK
    bigint available_minor
    timestamptz observed_at
    text source_ref
  }
```

`edge_terms.pool_id` is nullable. Bank identifiers are UUID strings in the API. Ormar 0.31 stores them as `CHAR(36)`, so the physical column type is `CHAR(36)`.

### 5.2 Modelling choices

**Banks and currencies.** A bank has a format-valid 8- or 11-character BIC, ISO 3166-1 alpha-2 country, and an active flag. A currency has an ISO 4217 code and a minor-unit exponent between 0 and 6. The demo uses `EUR` and `IDR`, both with `minor_unit = 2`. That IDR exponent is a synthetic demo convention from the specification: displayed whole-rupiah amounts are stored as hundredths. After a currency is referenced by a node, a trigger prevents changing `minor_unit`.

**Bank-currency nodes.** The graph vertex is `(bank_id, currency_code)`. `UNIQUE(bank_id, currency_code)` prevents duplicate nodes. A trigger keeps node identity immutable after insert.

**Directed correspondent relationships.** An edge is `TRANSFER` or `FX` and carries a channel so parallel products can coexist. Reverse edges are never inferred. Source and target must differ. `UNIQUE(from_node_id, to_node_id, kind, channel)` prevents accidental duplicates.

**Versioned commercial conditions.** `edge_terms` store fee, limits, ETA, baseline success probability, enablement, and an optional liquidity pool. Validity is the half-open range `[valid_from, valid_to)`. The migration enables `btree_gist` and adds a GiST exclusion constraint that rejects overlapping ranges for the same edge. Posting a new term closes the current open term inside a transaction after Ormar `select_for_update()` locks the edge row. Backdated replacements return HTTP 409 `TERM_BACKDATED`. Disabling a corridor appends a new term with `is_enabled = false`.

**Historical FX quotes.** Quotes are append-only and may be published only for FX edges. The latest quote is ordered by `as_of DESC, id DESC`. Rates are `NUMERIC(38, 18)` and serialized as strings. `UNIQUE(edge_id, as_of, source_ref)` prevents duplicate publications.

**Liquidity pools and observations.** A pool belongs to a destination node and is unique on `(node_id, account_ref)`. Observations are append-only. A term may attach a pool only if that pool belongs to the edge destination; a trigger enforces this even if application validation is bypassed.

**Normalization.** Banks, currencies, nodes, edges, terms, quotes, pools, and observations are separate relations. Commercial conditions live on versioned term rows so historical calculations can reconstruct the conditions that were in force.

**Indexing.** Join foreign keys are indexed. Adjacency indexes exist on `edges(from_node_id, kind)` and `edges(to_node_id)`. Term lookup uses `(edge_id, valid_from DESC)` plus the exclusion index. Quote and observation history use `(edge_id, as_of DESC, id DESC)` and `(pool_id, observed_at DESC, id DESC)`.

**Transaction isolation.** Term replacement runs in a transaction and locks the edge row before closing the current term. Snapshot isolation for routing is a Milestone 2 requirement: REPEATABLE READ, one logical timestamp, bulk reads, then release the connection before search.

**Referential integrity.** Nodes reference banks and currencies. Edges reference nodes. Terms reference edges and optional pools. Quotes reference edges. Observations reference pools. The API exposes no hard-delete endpoints for referenced network data. Banks are deactivated through `is_active`.

**Immutable snapshots and replay.** These are planned for Milestone 2. The current schema already versions the inputs that a snapshot would freeze: terms, quotes, and liquidity observations.

### 5.3 Why PostgreSQL is the authoritative store

The hard problems in this domain are integrity, time-versioning, and exact numeric storage. PostgreSQL provides exclusion constraints, transactional DDL via Alembic, `NUMERIC`, and `TIMESTAMPTZ`. A separate graph database would duplicate the network and create a second source of truth. Route search needs a consistent adjacency list built from relational rows. Neo4j is therefore out of scope unless a later measured workload shows that in-memory search is insufficient.

Alembic is the schema authority. The API does not call `create_all()` at startup.

---

## 6. Financial Domain Modelling

### 6.1 Why vertices are bank-currency pairs

A correspondent hop and an FX conversion are different operations. `DEMO-SG` holding EUR is a different vertex from `DEMO-SG` holding IDR. Collapsing both into one bank node would hide the conversion. Currency-node modelling makes that distinction structural.

### 6.2 TRANSFER versus FX

| Kind | Bank rule | Currency rule | Meaning |
|---|---|---|---|
| `TRANSFER` | Different banks | Same currency | Correspondent movement of one currency |
| `FX` | Same bank | Different currencies | Conversion inside one institution |

The application validates these rules. PostgreSQL triggers enforce them on insert and update. An illegal transfer such as `SG/EUR -> SG/IDR` with `kind=TRANSFER` returns HTTP 422 `INVALID_TRANSFER_EDGE`.

### 6.3 Precision and planned hop arithmetic

Milestone 1 stores amounts as integer minor units and rates as `NUMERIC`. Request and response models use `Decimal` for probabilities and FX rates. The hop-level calculation engine is specified for Milestone 2 and is unimplemented. The planned rules are:

- money is stored and ranked as integers in currency minor units;
- quotes and conversion use `Decimal`;
- `fee = fee_minor + ceil(input_minor * fee_bps / 10000)`;
- a hop is rejected if `fee >= input`;
- `TRANSFER` output equals `input - fee`;
- `FX` output is `ROUND_HALF_EVEN` of `net_minor / 10^source_exponent * rate * 10^target_exponent`;
- percentage fees use `ROUND_CEILING` so fees are not understated;
- a pool limits the destination output amount, and repeated use of the same pool on one path is aggregated;
- path duration is the sum of hop estimates;
- path success probability is the product of hop probabilities, assuming conditional independence. That product is a heuristic.

Economic cost is defined against a reference rate:

```text
reference_payout = convert(source_amount, reference_rate)
economic_cost_source_minor = source_amount_minor - convert_back(actual_payout, reference_rate)
```

Cost may be negative if a route beats the reference. Fees are reported by currency. Mixed-currency minor-unit amounts are never summed.

### 6.4 Synthetic EUR to IDR example

The following figures are the **specified Milestone 2 golden fixture**. They are design expectations for a future optimizer.

Send `1000.00 EUR` = `100000` minor units. Reference rate `17000` IDR per EUR. All `fee_bps = 0`.

| Path | EUR transfer fee | EUR FX fee | IDR fee | ETA per hop (s) | Success per hop | Payout IDR minor | Cost EUR cents |
|---|---:|---:|---:|---|---|---:|---:|
| A: EU/EUR -> SG/EUR -> SG/IDR -> ID/IDR | 100 | 100 | 0 | 400, 400, 400 | 0.99, 0.99, 0.99 | 1,696,600,000 | 200 |
| B: EU/EUR -> MY/EUR -> MY/IDR -> ID/IDR | 300 | 100 | 0 | 200, 200, 200 | 0.995, 0.995, 0.995 | 1,693,200,000 | 400 |

Worked arithmetic for path A:

```text
EU/EUR --TRANSFER fee 100--> SG/EUR     100000 - 100 = 99900 EUR minor
SG/EUR --FX fee 100, rate 17000--> SG/IDR
        net = 99800 EUR minor = 998.00 EUR
        998.00 * 17000 = 16,966,000.00 IDR = 1,696,600,000 IDR minor
SG/IDR --TRANSFER fee 0--> ID/IDR       payout 1,696,600,000
```

Under the specification, `MIN_COST` prefers A. `MIN_LATENCY` and `MAX_RELIABILITY` prefer B. Both routes lie on the Pareto frontier because A is cheaper while B is faster and more reliable. If the SG/IDR pool has only `1600000000` IDR minor units, A becomes infeasible and B should win.

---

## 7. Routing Optimization Algorithm

**Status: planned for Milestone 2.** The repository contains no solver.

### 7.1 Directed graph

The planned graph is an immutable adjacency list keyed by bank-currency node. Each edge carries one applicable term, an FX quote when the edge is `FX`, a liquidity observation, baseline or model estimates, and stable identifiers. Edges are directed. A cycle in the stored network must terminate without revisiting a node.

### 7.2 Limitations of Dijkstra for this problem

Dijkstra requires a fixed, nonnegative, additive edge cost. Correspondent routing violates those assumptions:

- fees depend on the amount arriving at the hop;
- FX changes both currency and amount;
- liquidity is a path-level resource;
- the objective may be cost, latency, reliability, or a weighted combination;
- hard constraints can eliminate a path even when its additive cost is low.

The specification allows Dijkstra only as a diagnostic baseline on a simplified graph with fixed common-currency costs. The ranking algorithm is constrained bounded search.

### 7.3 Constrained bounded search

The planned solver enumerates simple paths up to a hop limit. Default `max_hops` is 6; the hard cap is 10. Search complexity is potentially exponential in hop count and branching factor.

A search state contains current node, current amount, visited nodes, path, pool consumption, cumulative duration, and cumulative reliability. An outgoing edge is expanded at most once per state. Pruning is allowed only when it is mathematically safe, for example when accumulated nonnegative duration already exceeds `max_eta_seconds`, or when the success-probability product is already below the minimum.

```text
search(source, target, amount, constraints, budget):
    frontier <- [State(source, amount, visited={source})]
    candidates <- []
    while frontier and budget remains:
        state <- pop(frontier)
        if state.node == target:
            candidates.append(state)
            continue
        if state.hops == max_hops:
            continue
        for edge in outgoing(state.node):
            if edge.to in state.visited: continue
            if edge fails hard constraints: continue
            next <- apply_hop(state, edge)
            if next is infeasible: continue
            if safe_prune(next, constraints): continue
            frontier.append(next)
    if budget exhausted:
        return SEARCH_LIMIT_REACHED, result_is_complete=false
    if candidates is empty:
        return NO_FEASIBLE_ROUTE
    return rank(candidates, strategy)[:top_k]
```

A complete exhaustive search within the hop limit can guarantee that the returned ranking is optimal **among simple paths of at most `max_hops`**. If the expansion or wall-clock budget is reached, the API must return `SEARCH_LIMIT_REACHED` and `result_is_complete=false`. Partial candidates must be labelled as incomplete results.

### 7.4 Strategies

Let `C` be reference-based cost in source minor units, `T` estimated duration in seconds, and `P` estimated path success probability.

| Strategy | Objective |
|---|---|
| `MIN_COST` | Minimize `C`, equivalently maximize payout |
| `MIN_LATENCY` | Minimize `T` |
| `MAX_RELIABILITY` | Maximize `P` |
| `BALANCED` | Minimize `w_c * (C / max(1, amount)) + w_t * (T / time_scale) + w_r * (1 - P)` |

Balanced weights are nonnegative and sum to 1. Secondary ties break by cost, duration, descending probability, then lexicographic edge identifiers. `top_k` is between 1 and 20.

A route dominates another only if it is no worse on cost, ETA, and risk, and strictly better on at least one. The planned API returns that Pareto set over evaluated candidates.

### 7.5 Visual comparison of the fixture routes

```mermaid
flowchart LR
  EU_EUR[DEMO-EU / EUR] -->|TRANSFER fee 100| SG_EUR[DEMO-SG / EUR]
  SG_EUR -->|FX fee 100| SG_IDR[DEMO-SG / IDR]
  SG_IDR -->|TRANSFER fee 0| ID_IDR[DEMO-ID / IDR]

  EU_EUR -->|TRANSFER fee 300| MY_EUR[DEMO-MY / EUR]
  MY_EUR -->|FX fee 100| MY_IDR[DEMO-MY / IDR]
  MY_IDR -->|TRANSFER fee 0| ID_IDR
```

Path A is cheaper. Path B is faster and has a higher baseline success product. The preferred route depends on the strategy and on whether liquidity or enablement removes one of the corridors.

---

## 8. Artificial Intelligence and Machine Learning

**Status: planned for Milestone 3.** The repository contains no model training, MLflow tracking, or prediction service.

The solver must work without a model. Until Milestone 3, hop duration and success probability come from versioned `edge_terms.base_eta_seconds` and `base_success_probability`. Those fields already exist and are writable through Swagger.

The planned ML design is deliberately narrow:

- regression predicts hop duration in seconds;
- classification estimates hop success probability;
- features are taken as of decision time only: corridor, amount band, hour, liquidity ratio, and historical outcomes available before the decision timestamp;
- evaluation uses a chronological split, MAE and p95 absolute error for duration, and Brier score, log loss, and calibration for success;
- MLflow records dataset provenance and actual metrics;
- if the artifact is missing, the hash mismatches, or the feature schema is incompatible, the engine falls back to term baselines and records `prediction_source`.

Machine learning is used for prediction. Fee, FX, payout, and constraint checks remain deterministic. An LLM is outside the numeric decision loop.

Any future training set will be generated by a seeded simulator. Synthetic metrics describe simulator behaviour. No model has been trained, so this README reports no accuracy figure.

---

## 9. Architectural Design Decisions and Trade-offs

### 9.1 PostgreSQL versus a dedicated graph database

| | |
|---|---|
| Problem | The network is relational and temporal, while search is graphical |
| Alternatives | Neo4j as system of record; dual-write PostgreSQL and a graph store |
| Selected | PostgreSQL only; in-memory graph built later from a snapshot |
| Justification | Versioned fees, exclusion constraints, and exact numerics are relational problems |
| Advantages | One source of truth, strong integrity, simpler operations |
| Limitations | Deep path queries stay in process memory |
| Reconsider | If measured snapshot build or search cost exceeds the operational budget |

### 9.2 Modular monolith versus microservices

| | |
|---|---|
| Problem | Administration, search, and later ML have different runtime profiles |
| Alternatives | Separate network, routing, and model services from day one |
| Selected | One FastAPI process with internal module boundaries |
| Justification | Milestone 1 has no independent scaling need; distributed transactions would add failure modes before the domain exists |
| Advantages | Local Compose stays small; consistency is easier |
| Limitations | CPU-bound search will share a process with HTTP until it is isolated onto a worker thread or process |
| Reconsider | When routing load or model serving needs an independent lifecycle |

### 9.3 Ormar versus alternative ORMs

| | |
|---|---|
| Problem | The specification requires Ormar as the application ORM |
| Alternatives | SQLAlchemy ORM, SQLModel, raw asyncpg |
| Selected | Ormar 0.31 with `DatabaseConnection`, asyncpg, and Alembic |
| Justification | Async FastAPI integration, Pydantic-compatible models, explicit PostgreSQL constraints in migrations |
| Advantages | Typed models with one application ORM |
| Limitations | Ormar stores UUIDs as `CHAR(36)`; some PostgreSQL features still need explicit SQL |
| Reconsider | If Ormar cannot express REPEATABLE READ snapshot reads cleanly; the specification already allows parameterized SQL for that case |

SQLAlchemy Core remains in the stack because Ormar and Alembic depend on it. Application models are Ormar models.

### 9.4 In-memory graph processing versus database-driven graph traversal

| | |
|---|---|
| Problem | Route search needs amount, visited set, and pool consumption at every hop |
| Alternatives | Recursive SQL, graph database traversal |
| Selected | Planned in-memory adjacency list after a bulk snapshot read |
| Justification | Search state is computational; repeated database hops would mix live market state into the calculation |
| Advantages | Deterministic replay from one snapshot |
| Limitations | Memory grows with graph size; search must be bounded |
| Reconsider | If representative graphs no longer fit the process budget |

### 9.5 Deterministic optimization versus ML-based prediction

| | |
|---|---|
| Problem | Duration and success are uncertain; fees and limits are contractual |
| Alternatives | Let a model choose the route; use static terms only |
| Selected | Deterministic constraints and money math; ML only for estimates |
| Justification | A model must leave over-limit hops and FX rates under explicit financial rules |
| Advantages | Explainable decisions and a working fallback |
| Limitations | Baseline probabilities are heuristics |
| Reconsider | The estimate source may change; hard constraints remain deterministic |

### 9.6 Real-time database queries versus immutable network snapshots

| | |
|---|---|
| Problem | Quotes and liquidity can change while search is running |
| Alternatives | Read live rows during expansion; cache the latest network in process memory |
| Selected | Planned REPEATABLE READ snapshot, persisted and hashed before search |
| Justification | Replay and explanation require the exact inputs that were used |
| Advantages | Historical decisions remain stable after a reroute |
| Limitations | Snapshot build adds latency; liquidity remains an observation |
| Reconsider | If snapshot construction becomes the dominant cost on measured workloads |

---

## 10. Performance and Scalability

No Locust run, latency percentile, or throughput figure has been measured. The numbers below are **engineering targets from the specification**.

| Target | Intended evaluation |
|---|---|
| Snapshot reads | Bounded bulk queries |
| Search | p95 <= 500 ms on a documented 1000-node / 5000-edge graph, 6 hops, 10 concurrent clients, >= 95% complete runs |
| Completeness | Report `SEARCH_LIMIT_REACHED` when the budget is exhausted |

**Implemented now**

- Async FastAPI handlers and Ormar/`asyncpg` access.
- Connection pool defaults: `pool_size=10`, `min_connections=1`, `max_overflow=5`.
- Indexes for node, edge, term, quote, and observation lookup.

**Planned**

- Isolate CPU-bound search from the ASGI event loop.
- Horizontal scale-out of stateless API replicas, with PostgreSQL remaining the consistency point.
- Locust scenarios at several graph sizes and concurrency levels.
- Prometheus metrics for request latency, snapshot time, solver time, expansions, search-limit count, and no-route count.
- Optional Grafana dashboards.

Likely bottlenecks, once routing exists, are snapshot construction, combinatorial search, and database pool saturation under concurrent optimize requests. Those hypotheses require measurement before they can be treated as findings.

---

## 11. Reliability and Operational Excellence

**Implemented**

- Structured error body: `{"error": {"code", "message", "details?"}}`.
- HTTP mapping: 422 validation, 404 missing references, 409 conflicts, 401 for a missing or invalid API key, 503 when the admin key is required and unconfigured or the database is unavailable.
- Term updates use a transaction and an edge row lock.
- `/health/live` reports process liveness. `/health/ready` checks database access.
- Alembic upgrade and downgrade are covered by an integration test.
- Local Compose waits for PostgreSQL health, runs migrations, then starts the API.

**Planned**

- Routing idempotency keys and concurrent duplicate handling.
- Snapshot persistence and deterministic replay.
- Structured JSON request logs with correlation identifiers.
- Prometheus `/metrics`, alerting, Grafana, and GitHub Actions CI.

This system submits no payment instructions. Retry policy for outbound bank connectors is therefore out of scope. Transient infrastructure failures remain an operational concern for later milestones.

---

## 12. Interactive API Demonstration

Open [http://localhost:8000/docs](http://localhost:8000/docs) after Compose is healthy. Local demo mode does not require an API key.

The responses below were captured from the running Milestone 1 API. Identifiers and timestamps vary between environments. If `EUR` or `IDR` already exists, currency creation returns HTTP 409 `CURRENCY_EXISTS`; list the currencies and continue. Use the identifiers returned by your own calls.

### 12.1 Register banks

```http
POST /api/v1/banks
Content-Type: application/json

{"bic":"NPAYEU3A","name":"DEMO-EU","country_code":"DE"}
```

```json
{
  "id": "6920cba2-4ec9-419e-91ab-631e885380c5",
  "bic": "NPAYEU3A",
  "name": "DEMO-EU",
  "country_code": "DE",
  "is_active": true,
  "created_at": "2026-12-22T13:26:50.942710Z",
  "updated_at": "2026-12-22T13:26:50.942710Z"
}
```

Create `DEMO-SG` (`NPAYSG3A`, `SG`) and `DEMO-ID` (`NPAYID3A`, `ID`) the same way. These BICs are synthetic format-valid labels.

A bank can later be renamed:

```http
PATCH /api/v1/banks/6920cba2-4ec9-419e-91ab-631e885380c5
{"name":"DEMO-EU-UPDATED"}
```

### 12.2 Create currencies and currency nodes

```http
POST /api/v1/currencies
{"code":"EUR","minor_unit":2}

POST /api/v1/bank-nodes
{"bank_id":"6920cba2-4ec9-419e-91ab-631e885380c5","currency_code":"EUR"}
```

```json
{"id": 4, "bank_id": "6920cba2-4ec9-419e-91ab-631e885380c5", "currency_code": "EUR"}
```

Create `SG/EUR`, `SG/IDR`, and `ID/IDR` as well. Record the returned node identifiers.

### 12.3 Configure correspondent banking relationships

```http
POST /api/v1/correspondent-links
{"from_node_id":4,"to_node_id":5,"kind":"TRANSFER","channel":"demo-eur"}
```

```json
{
  "id": 3,
  "from_node_id": 4,
  "to_node_id": 5,
  "kind": "TRANSFER",
  "channel": "demo-eur",
  "created_at": "2026-12-22T13:26:50.987980Z"
}
```

Create the FX edge `SG/EUR -> SG/IDR` and the payout transfer `SG/IDR -> ID/IDR`. An illegal transfer across currencies is rejected:

```json
{
  "error": {
    "code": "INVALID_TRANSFER_EDGE",
    "message": "TRANSFER requires identical currencies and different banks"
  }
}
```

### 12.4 Configure fees and FX rates

```http
POST /api/v1/liquidity-pools
{"node_id":6,"account_ref":"SG-IDR-POOL"}
```

```json
{"id": 1, "node_id": 6, "account_ref": "SG-IDR-POOL"}
```

```http
POST /api/v1/edge-terms
{
  "edge_id": 4,
  "pool_id": 1,
  "fee_minor": 100,
  "fee_bps": 0,
  "min_minor": 1,
  "max_minor": 10000000,
  "base_eta_seconds": 400,
  "base_success_probability": "0.99",
  "is_enabled": true
}
```

```json
{
  "id": 3,
  "edge_id": 4,
  "pool_id": 1,
  "valid_from": "2026-12-22T13:26:51.005872Z",
  "valid_to": null,
  "fee_minor": 100,
  "fee_bps": 0,
  "min_minor": 1,
  "max_minor": 10000000,
  "base_eta_seconds": 400,
  "base_success_probability": "0.99000000",
  "is_enabled": true
}
```

```http
POST /api/v1/fx-quotes
{
  "edge_id": 4,
  "rate": "17000",
  "expires_at": "2026-12-22T14:26:50.932331Z",
  "source_ref": "synthetic-demo"
}
```

```json
{
  "id": 1,
  "edge_id": 4,
  "rate": "17000",
  "as_of": "2026-12-22T13:26:51.010085Z",
  "expires_at": "2026-12-22T14:26:50.932331Z",
  "source_ref": "synthetic-demo"
}
```

`expires_at` must be in the future relative to `as_of`. If `as_of` is omitted, the API uses the current UTC time.

### 12.5 Set available liquidity

```http
POST /api/v1/liquidity
{
  "pool_id": 1,
  "available_minor": 2000000000,
  "source_ref": "synthetic-demo"
}
```

```json
{
  "id": 1,
  "pool_id": 1,
  "available_minor": 2000000000,
  "observed_at": "2026-12-22T13:26:51.013603Z",
  "source_ref": "synthetic-demo"
}
```

Disable a corridor by posting a later term with `"is_enabled": false`. The previous open term is closed at the new `valid_from`.

### 12.6 Request payment route optimization

**Planned for Milestone 2.** The following request is the specified contract. The endpoint is absent from the current API.

```json
{
  "source_node_id": 1,
  "target_node_id": 6,
  "amount_minor": 100000,
  "strategy": "MIN_COST",
  "reference_rate": "17000",
  "top_k": 3,
  "constraints": {
    "max_hops": 6,
    "max_eta_seconds": 7200,
    "min_success_probability": "0.90",
    "max_quote_age_seconds": 3600,
    "max_liquidity_age_seconds": 3600,
    "excluded_bank_ids": []
  }
}
```

The specified successful response shape for fixture A is:

```json
{
  "run_id": "00000000-0000-4000-8000-000000000001",
  "status": "COMPLETED",
  "result_is_complete": true,
  "source_currency": "EUR",
  "target_currency": "IDR",
  "reference_rate": "17000",
  "algorithm_version": "bounded-search-v1",
  "prediction_source": "baseline",
  "liquidity_reserved": false,
  "candidates": [
    {
      "rank": 1,
      "path": ["DEMO-EU/EUR", "DEMO-SG/EUR", "DEMO-SG/IDR", "DEMO-ID/IDR"],
      "payout_minor": 1696600000,
      "total_cost_source_minor": 200,
      "eta_seconds": 1200,
      "estimated_success_probability": "0.970299",
      "fees_by_currency_minor": {"EUR": 200, "IDR": 0}
    }
  ]
}
```

### 12.7 Compare alternative routes

**Planned for Milestone 2.** After the optimizer exists, request `top_k = 3` and compare path A and path B on payout, cost, ETA, and success probability. `MIN_COST` is specified to prefer A. `MIN_LATENCY` and `MAX_RELIABILITY` are specified to prefer B.

### 12.8 Modify banking conditions and observe rerouting

**Planned for Milestone 2.** The current API can already change the inputs that a later optimizer would read:

1. Publish a new liquidity observation with `available_minor = 1600000000` on the SG/IDR pool.
2. Append a disabled term on the Singapore EUR transfer.
3. Publish a later FX quote.

Once routing exists, those changes should cause a new optimize call to prefer path B, while the original run remains inspectable.

### 12.9 Replay a historical routing decision

**Planned for Milestone 2.** Replay will use `POST /api/v1/routes/{id}/replay` and the stored snapshot. The original ranking must remain unchanged after fees, quotes, or liquidity have moved.

There is no seed script in Milestone 1. Configure the network through Swagger or the HTTP API.

---

## 13. Technology Stack

| Technology | Architectural purpose |
|---|---|
| Python 3.12 | Implementation language required by the specification |
| FastAPI / Uvicorn | Typed HTTP API, OpenAPI, and ASGI lifecycle |
| Pydantic | Request and response contracts, separate from persistence models |
| Ormar 0.31 | Application ORM and async repository access |
| asyncpg | PostgreSQL async driver used by Ormar |
| PostgreSQL 16.9 | Authoritative network store, constraints, and time-versioned history |
| Alembic | Schema migrations; the API does not create tables |
| SQLAlchemy Core | Dependency of Ormar and Alembic; used for migrations and engine plumbing |
| psycopg | Synchronous driver for Alembic |
| Docker Compose | Local API, migration job, and PostgreSQL |
| pytest / HTTPX | Unit, integration, and API tests against real PostgreSQL |
| Ruff | Lint and import order |

NetworkX, XGBoost, MLflow, Locust, Prometheus, Grafana, and Kubernetes appear in the specification and are absent from the current dependency set.

---

## 14. Testing Strategy

| Layer | Current coverage | Later requirement |
|---|---|---|
| Unit | BIC, edge-kind, term, and quote validation | Fee rounding, FX conversion, JPY and KWD exponents, overflow |
| Integration | Alembic upgrade and downgrade, TRANSFER trigger, term exclusion | Isolation, concurrency, snapshot consistency, replay |
| End-to-end | Create a network through the API, reject illegal edges, admin key boundary | Seeded routing fixtures and OpenAPI example validation |
| Property | Planned | Exhaustive oracle on small random graphs |
| Financial calculation | Planned with the money engine | Integer fees, Decimal FX, rounding modes |
| Algorithm correctness | Planned with the solver | Golden fixtures, cycles, no-route, stable ties |
| Performance | Planned | Locust and documented graph benchmarks |

Verified local result: `pytest -q` reported **10 passed**. That figure describes the current Milestone 1 suite.

```bash
docker compose up -d postgres
alembic upgrade head
pytest -q
```

---

## 15. Quick Start

Requirements: Docker Compose. Host-side tests also need Python 3.12.

```bash
git clone https://github.com/MishaAisner/NusantaraPay-Payment-Routing-Engine.git
cd NusantaraPay-Payment-Routing-Engine
cp .env.example .env
docker compose up --build
```

Compose injects local database credentials and runs `alembic upgrade head` in the `migrate` service before the API starts. `.env` is used for host-side processes. The Compose file itself does not require `.env`.

- Swagger: [http://localhost:8000/docs](http://localhost:8000/docs)
- Liveness: `GET /health/live`
- Readiness: `GET /health/ready`
- PostgreSQL on the host: `127.0.0.1:5435`

These endpoints and the Compose health checks were verified against the local stack. Host-side `alembic upgrade head` reported revision `0001_m1_network`.

Host-side migrations and tests:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.lock
pip install -e ".[dev]"
docker compose up -d postgres
export DATABASE_URL=postgresql+asyncpg://nusantara:nusantara_local@localhost:5435/nusantarapay
export ALEMBIC_DATABASE_URL=postgresql+psycopg://nusantara:nusantara_local@localhost:5435/nusantarapay
alembic upgrade head
pytest -q
```

Demonstration data is currently created through Swagger, as shown in section 12. A seed command is specified for a later milestone and is unimplemented.

To require an API key, set `ADMIN_API_KEY` in the API environment, then send `X-API-Key` on administration requests. Setting `DEMO_MODE=false` also enables the key check; if the key is then empty, administration requests return HTTP 503.

---

## 16. Roadmap and Known Limitations

| Milestone | Scope | Status |
|---|---|---|
| M1 | FastAPI, Ormar, Compose, network schema, Swagger CRUD | Implemented |
| M2 | Money engine, snapshots, bounded search, persisted runs, replay | Planned |
| M3 | Seeded simulation, model training, evaluation, fallback | Planned |
| M4 | Metrics, Locust, CI, optional deployment manifests | Planned |

Known limitations:

- All banks, BICs, fees, quotes, and liquidity figures are synthetic.
- Predicted reliability, once implemented, will be a heuristic or a model estimate.
- Liquidity observations are simulated balances. They are not reservations.
- There is no SWIFT, SEPA, BI-FAST, KYC, AML, ledger, or custody integration.
- Routing, replay, ML, metrics, seed data, and CI are specified and currently absent from the code.
- Ormar persists bank identifiers as `CHAR(36)`.
- Local demo mode leaves administration endpoints open while `ADMIN_API_KEY` is empty.
- No performance benchmark has been run.
- The demo stores IDR with two minor digits, following the specification fixture.

The project is a routing-engine design with a working network foundation. It is a portfolio system for architecture and engineering demonstration.

---

## 17. References

Official documentation and standards:

- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [Ormar documentation](https://ormar-orm.github.io/ormar/latest/)
- [Ormar installation and PostgreSQL backend](https://ormar-orm.github.io/ormar/latest/install/)
- [Ormar transaction handling](https://collerek.github.io/ormar/latest/transactions/)
- [PostgreSQL constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
- [PostgreSQL range types and exclusion constraints](https://www.postgresql.org/docs/current/rangetypes.html)
- [PostgreSQL CREATE TABLE](https://www.postgresql.org/docs/current/sql-createtable.html)
- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Alembic documentation](https://alembic.sqlalchemy.org/)
- [ISO 4217 currency codes](https://www.iso.org/iso-4217-currency-codes.html)
- [ISO 9362 BIC](https://www.iso.org/standard/84108.html)
- [ISO 3166 country codes](https://www.iso.org/iso-3166-country-codes.html)

Internal design notes:

- [Architecture](docs/architecture.md)
- [Database](docs/database.md)
- [Implementation plan](docs/implementation-plan.md)
- [ADR 0001: PostgreSQL only](docs/adr/0001-postgresql-only.md)
- [ADR 0002: currency-node graph](docs/adr/0002-currency-node-graph.md)
- [ADR 0003: versioned inputs](docs/adr/0003-versioned-inputs.md)

---

## License

MIT. See [LICENSE](LICENSE).
