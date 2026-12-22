# ADR 0003: Versioned commercial inputs

## Status

Accepted

## Context

Fees, limits and enablement change over time. Historical route calculations must remain explainable after those changes.

## Decision

`edge_terms` are time-versioned. A change closes the current term and appends a new one. Quotes and liquidity observations are append-only. Overlapping term ranges for the same edge are rejected by a PostgreSQL exclusion constraint. Backdating an already effective term is rejected by the admin API.

## Consequences

- Disabling an edge creates a new disabled term rather than mutating history.
- Later replay can reconstruct the inputs that were valid at decision time.
