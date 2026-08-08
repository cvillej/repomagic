-- Reference DDL for provenance schema (H2 scope 33 sketch).
-- NOT applied by Alembic yet — see docs/GRAPH_SCHEMA.md.

CREATE SCHEMA IF NOT EXISTS provenance;

CREATE TYPE provenance.edge_confidence AS ENUM (
    'confident',
    'hypothesis'
);

CREATE TYPE provenance.resolution_method AS ENUM (
    'same_file_ast',
    'import_resolved',
    'name_heuristic',
    'unresolved'
);

CREATE TYPE provenance.unresolved_reason AS ENUM (
    'no_candidate',
    'ambiguous',
    'framework_opaque',
    'other'
);

CREATE TABLE provenance.evidence (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    edge_id          TEXT NOT NULL,
    repo_id          BIGINT NOT NULL REFERENCES inventory.repo (id) ON DELETE CASCADE,
    index_run_id     BIGINT NOT NULL REFERENCES inventory.index_run (id) ON DELETE CASCADE,
    from_symbol_id   TEXT NOT NULL,
    to_symbol_id     TEXT NOT NULL,
    call_site_id     TEXT NOT NULL,
    import_id        TEXT,
    confidence       provenance.edge_confidence NOT NULL,
    method           provenance.resolution_method NOT NULL,
    note             TEXT,
    payload          JSONB,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_evidence_edge_per_run UNIQUE (index_run_id, edge_id)
);

CREATE INDEX idx_evidence_repo_id ON provenance.evidence (repo_id);
CREATE INDEX idx_evidence_index_run_id ON provenance.evidence (index_run_id);
CREATE INDEX idx_evidence_call_site_id ON provenance.evidence (call_site_id);

CREATE TABLE provenance.unresolved (
    id                     BIGSERIAL PRIMARY KEY,
    repo_id                BIGINT NOT NULL REFERENCES inventory.repo (id) ON DELETE CASCADE,
    index_run_id           BIGINT NOT NULL REFERENCES inventory.index_run (id) ON DELETE CASCADE,
    call_site_id           TEXT NOT NULL,
    reason                 provenance.unresolved_reason NOT NULL,
    candidates_considered  INTEGER,
    note                   TEXT,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_unresolved_call_site_per_run UNIQUE (index_run_id, call_site_id)
);

CREATE INDEX idx_unresolved_repo_id ON provenance.unresolved (repo_id);
CREATE INDEX idx_unresolved_index_run_id ON provenance.unresolved (index_run_id);
