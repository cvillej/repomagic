// Reference constraints for Neo4j structure store (H2 scope 33 sketch; P21 :IMPORTS delta).
// See docs/GRAPH_SCHEMA.md.

// Symbol identity within a repo (active snapshot strategy: one node per repo_id + symbol_id).
CREATE CONSTRAINT symbol_repo_id_symbol_id IF NOT EXISTS
FOR (s:Symbol)
REQUIRE (s.repo_id, s.symbol_id) IS UNIQUE;

// Idempotent CALLS edge upsert per index run.
CREATE CONSTRAINT calls_edge_id IF NOT EXISTS
FOR ()-[r:CALLS]-()
REQUIRE r.edge_id IS UNIQUE;

// File identity within a repo (P21).
CREATE CONSTRAINT file_repo_id_path IF NOT EXISTS
FOR (f:File)
REQUIRE (f.repo_id, f.path) IS UNIQUE;

// Package identity within a repo (P21).
CREATE CONSTRAINT package_repo_id_module_path IF NOT EXISTS
FOR (p:Package)
REQUIRE (p.repo_id, p.module_path) IS UNIQUE;

// Idempotent IMPORTS edge upsert per index run (P21).
CREATE CONSTRAINT imports_edge_id IF NOT EXISTS
FOR ()-[r:IMPORTS]-()
REQUIRE r.edge_id IS UNIQUE;
