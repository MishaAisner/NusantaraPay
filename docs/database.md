# Database — Milestone 1

PostgreSQL is the only authoritative store.

Ormar 0.31 stores UUID values as `CHAR(36)`. Bank identifiers remain UUID strings in the API and are persisted in that canonical form.

## Tables

| Table | Purpose |
|---|---|
| banks | Synthetic correspondent banks |
| currencies | ISO 4217 codes and minor-unit precision |
| bank_nodes | `(bank, currency)` graph nodes |
| edges | Directed TRANSFER or FX links |
| liquidity_pools | Synthetic destination liquidity accounts |
| edge_terms | Time-versioned fees, limits and enablement |
| fx_quotes | Append-only FX quotes |
| liquidity_observations | Append-only available liquidity |

## Integrity

- TRANSFER: same currency, different banks
- FX: same bank, different currencies
- Node identity cannot change after insert
- A term pool must belong to the destination node
- Edge terms cannot overlap for the same edge
- Quotes, observations and historical terms are not hard-deleted through the API

Routing, snapshot and outcome tables are introduced in later milestones.
