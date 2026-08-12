---
id: "H2-dual-store"
state: "shipped"
queue_position: 25
deps:
  - P3
---

## Problem

Product inventory + graph stores after path fidelity proves out.

## Approach

Postgres inventory schema + graph store per ARCHITECTURE.md. Inventory MCP + Zoekt MCP product surfaces. Shaping scopes first, then build. Optional barium enrichment deferred.

## Rabbit holes



## No-gos



## Done-when

Postgres 3NF inventory schema + graph persistence schema sketched and accepted; inventory and Zoekt MCP tool contracts sketched; MVP/architecture docs reflect dual-store as current H1 wedge. Barium optional/cut.
