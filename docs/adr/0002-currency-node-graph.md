# ADR 0002: Graph nodes are bank and currency pairs

## Status

Accepted

## Context

A correspondent transfer in EUR is a different hop from an FX conversion inside the same bank. Modelling only banks would hide currency conversion.

## Decision

A node is `(bank_id, currency_code)`. `TRANSFER` edges keep the currency and change bank. `FX` edges keep the bank and change currency. Reverse edges are never inferred.

## Consequences

- Network administration creates nodes explicitly.
- Path search in Milestone 2 visits currency nodes, not banks alone.
