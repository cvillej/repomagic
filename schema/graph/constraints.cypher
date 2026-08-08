// Reference constraints for Neo4j structure store (H2 scope 33 sketch).
// See docs/GRAPH_SCHEMA.md.

// Symbol identity within a repo (active snapshot strategy: one node per repo_id + symbol_id).
CREATE CONSTRAINT symbol_repo_id_symbol_id IF NOT EXISTS
FOR (s:Symbol)
REQUIRE (s.repo_id, s.symbol_id) IS UNIQUE;

// Idempotent CALLS edge upsert per index run.
CREATE CONSTRAINT calls_edge_id IF NOT EXISTS
FOR ()-[r:CALLS]-()
REQUIRE r.edge_id IS UNIQUE;
