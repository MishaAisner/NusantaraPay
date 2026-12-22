# ADR 0001: PostgreSQL as the only authoritative store

## Status

Accepted

## Context

The routing engine needs banks, currency nodes, versioned terms, quotes and liquidity observations. A graph database would duplicate the source of truth.

## Decision

Store the network in PostgreSQL. Later milestones will build an in-memory directed graph from a consistent PostgreSQL snapshot. Neo4j is not used.

## Consequences

- Integrity rules live in PostgreSQL constraints and triggers.
- Snapshot construction must use bounded bulk queries.
- Search runs in process memory, not in the database.
