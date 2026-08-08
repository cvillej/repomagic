-- Reference DDL for inventory schema (H2 scope 32 sketch).
-- NOT applied by Alembic yet — see docs/INVENTORY_SCHEMA.md.

CREATE SCHEMA IF NOT EXISTS inventory;

CREATE TYPE inventory.index_run_status AS ENUM (
    'running',
    'succeeded',
    'failed'
);

CREATE TYPE inventory.symbol_kind AS ENUM (
    'func',
    'method',
    'type',
    'var',
    'const',
    'other'
);

CREATE TABLE inventory.repo (
    id                          BIGSERIAL PRIMARY KEY,
    local_path                  TEXT NOT NULL,
    remote_url                  TEXT,
    summary                     TEXT,
    last_successful_index_run_id BIGINT,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_repo_local_path UNIQUE (local_path)
);

CREATE TABLE inventory.index_run (
    id               BIGSERIAL PRIMARY KEY,
    repo_id          BIGINT NOT NULL REFERENCES inventory.repo (id) ON DELETE CASCADE,
    started_at       TIMESTAMPTZ NOT NULL,
    finished_at      TIMESTAMPTZ,
    status           inventory.index_run_status NOT NULL,
    error_message    TEXT,
    parse_version    TEXT,
    extract_version  TEXT,
    resolve_version  TEXT,
    stats            JSONB
);

ALTER TABLE inventory.repo
    ADD CONSTRAINT fk_repo_last_successful_index_run
    FOREIGN KEY (last_successful_index_run_id)
    REFERENCES inventory.index_run (id)
    ON DELETE SET NULL;

CREATE INDEX idx_index_run_repo_id ON inventory.index_run (repo_id);

CREATE TABLE inventory.file (
    id            BIGSERIAL PRIMARY KEY,
    repo_id       BIGINT NOT NULL REFERENCES inventory.repo (id) ON DELETE CASCADE,
    path          TEXT NOT NULL,
    language      TEXT NOT NULL,
    content_hash  TEXT NOT NULL,
    size_bytes    BIGINT NOT NULL,
    mtime         TIMESTAMPTZ,
    index_run_id  BIGINT NOT NULL REFERENCES inventory.index_run (id) ON DELETE CASCADE,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_file_repo_path UNIQUE (repo_id, path)
);

CREATE INDEX idx_file_repo_id ON inventory.file (repo_id);
CREATE INDEX idx_file_index_run_id ON inventory.file (index_run_id);

CREATE TABLE inventory.symbol (
    id                 BIGSERIAL PRIMARY KEY,
    file_id            BIGINT NOT NULL REFERENCES inventory.file (id) ON DELETE CASCADE,
    index_run_id       BIGINT NOT NULL REFERENCES inventory.index_run (id) ON DELETE CASCADE,
    extract_symbol_id  TEXT NOT NULL,
    kind               inventory.symbol_kind NOT NULL,
    name               TEXT NOT NULL,
    qualified_name     TEXT,
    package_path       TEXT,
    receiver           TEXT,
    start_line         INTEGER NOT NULL,
    end_line           INTEGER,
    parent_symbol_id   BIGINT REFERENCES inventory.symbol (id) ON DELETE SET NULL,
    CONSTRAINT uq_symbol_file_extract_id UNIQUE (file_id, extract_symbol_id)
);

CREATE INDEX idx_symbol_file_id ON inventory.symbol (file_id);
CREATE INDEX idx_symbol_name ON inventory.symbol (name);
CREATE INDEX idx_symbol_qualified_name ON inventory.symbol (qualified_name);

CREATE TABLE inventory.import_decl (
    id                 BIGSERIAL PRIMARY KEY,
    file_id            BIGINT NOT NULL REFERENCES inventory.file (id) ON DELETE CASCADE,
    index_run_id       BIGINT NOT NULL REFERENCES inventory.index_run (id) ON DELETE CASCADE,
    extract_import_id  TEXT NOT NULL,
    imported_path      TEXT NOT NULL,
    alias              TEXT,
    is_dot             BOOLEAN NOT NULL DEFAULT FALSE,
    is_blank           BOOLEAN NOT NULL DEFAULT FALSE,
    start_line         INTEGER NOT NULL,
    end_line           INTEGER,
    CONSTRAINT uq_import_decl_file_extract_id UNIQUE (file_id, extract_import_id)
);

CREATE INDEX idx_import_decl_file_id ON inventory.import_decl (file_id);
