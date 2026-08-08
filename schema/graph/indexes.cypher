// Reference indexes for Neo4j structure store (H2 scope 33 sketch).
// See docs/GRAPH_SCHEMA.md.

CREATE INDEX symbol_repo_id IF NOT EXISTS FOR (s:Symbol) ON (s.repo_id);
CREATE INDEX symbol_repo_qualified_name IF NOT EXISTS FOR (s:Symbol) ON (s.repo_id, s.qualified_name);
CREATE INDEX symbol_repo_file_path IF NOT EXISTS FOR (s:Symbol) ON (s.repo_id, s.file_path);

CREATE INDEX calls_repo_id IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.repo_id);
CREATE INDEX calls_repo_run IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.repo_id, r.index_run_id);
CREATE INDEX calls_confidence IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.repo_id, r.confidence);
CREATE INDEX calls_call_site IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.call_site_id);
