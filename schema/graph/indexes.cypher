// Reference indexes for Neo4j structure store (H2 scope 33 sketch; P21 :IMPORTS delta).
// See docs/GRAPH_SCHEMA.md.

CREATE INDEX symbol_repo_id IF NOT EXISTS FOR (s:Symbol) ON (s.repo_id);
CREATE INDEX symbol_repo_qualified_name IF NOT EXISTS FOR (s:Symbol) ON (s.repo_id, s.qualified_name);
CREATE INDEX symbol_repo_file_path IF NOT EXISTS FOR (s:Symbol) ON (s.repo_id, s.file_path);

CREATE INDEX calls_repo_id IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.repo_id);
CREATE INDEX calls_repo_run IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.repo_id, r.index_run_id);
CREATE INDEX calls_confidence IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.repo_id, r.confidence);
CREATE INDEX calls_call_site IF NOT EXISTS FOR ()-[r:CALLS]-() ON (r.call_site_id);

CREATE INDEX file_repo_id IF NOT EXISTS FOR (f:File) ON (f.repo_id);
CREATE INDEX file_repo_path IF NOT EXISTS FOR (f:File) ON (f.repo_id, f.path);

CREATE INDEX package_repo_id IF NOT EXISTS FOR (p:Package) ON (p.repo_id);
CREATE INDEX package_repo_module_path IF NOT EXISTS FOR (p:Package) ON (p.repo_id, p.module_path);

CREATE INDEX imports_repo_id IF NOT EXISTS FOR ()-[r:IMPORTS]-() ON (r.repo_id);
CREATE INDEX imports_repo_run IF NOT EXISTS FOR ()-[r:IMPORTS]-() ON (r.repo_id, r.index_run_id);
CREATE INDEX imports_import_id IF NOT EXISTS FOR ()-[r:IMPORTS]-() ON (r.import_id);
