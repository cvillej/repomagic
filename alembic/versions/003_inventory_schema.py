"""Inventory schema (3NF) from schema/inventory/reference.sql.

Revision ID: 003
Revises: 002
Create Date: 2026-08-08
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "inventory"


def upgrade() -> None:
    op.execute(sa.text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))

    index_run_status = postgresql.ENUM(
        "running",
        "succeeded",
        "failed",
        name="index_run_status",
        schema=SCHEMA,
        create_type=False,
    )
    symbol_kind = postgresql.ENUM(
        "func",
        "method",
        "type",
        "var",
        "const",
        "other",
        name="symbol_kind",
        schema=SCHEMA,
        create_type=False,
    )
    op.execute(
        sa.text(
            f"CREATE TYPE {SCHEMA}.index_run_status AS ENUM "
            "('running', 'succeeded', 'failed')"
        )
    )
    op.execute(
        sa.text(
            f"CREATE TYPE {SCHEMA}.symbol_kind AS ENUM "
            "('func', 'method', 'type', 'var', 'const', 'other')"
        )
    )

    op.create_table(
        "repo",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("local_path", sa.Text(), nullable=False),
        sa.Column("remote_url", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("last_successful_index_run_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("local_path", name="uq_repo_local_path"),
        schema=SCHEMA,
    )

    op.create_table(
        "index_run",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "repo_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.repo.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            index_run_status,
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("parse_version", sa.Text(), nullable=True),
        sa.Column("extract_version", sa.Text(), nullable=True),
        sa.Column("resolve_version", sa.Text(), nullable=True),
        sa.Column("stats", postgresql.JSONB(), nullable=True),
        schema=SCHEMA,
    )
    op.create_index("idx_index_run_repo_id", "index_run", ["repo_id"], schema=SCHEMA)

    op.create_foreign_key(
        "fk_repo_last_successful_index_run",
        "repo",
        "index_run",
        ["last_successful_index_run_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="SET NULL",
    )

    op.create_table(
        "file",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "repo_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.repo.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("language", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("mtime", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "index_run_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.index_run.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("repo_id", "path", name="uq_file_repo_path"),
        schema=SCHEMA,
    )
    op.create_index("idx_file_repo_id", "file", ["repo_id"], schema=SCHEMA)
    op.create_index("idx_file_index_run_id", "file", ["index_run_id"], schema=SCHEMA)

    op.create_table(
        "symbol",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "file_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.file.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "index_run_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.index_run.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("extract_symbol_id", sa.Text(), nullable=False),
        sa.Column("kind", symbol_kind, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("qualified_name", sa.Text(), nullable=True),
        sa.Column("package_path", sa.Text(), nullable=True),
        sa.Column("receiver", sa.Text(), nullable=True),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.Column(
            "parent_symbol_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.symbol.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.UniqueConstraint("file_id", "extract_symbol_id", name="uq_symbol_file_extract_id"),
        schema=SCHEMA,
    )
    op.create_index("idx_symbol_file_id", "symbol", ["file_id"], schema=SCHEMA)
    op.create_index("idx_symbol_name", "symbol", ["name"], schema=SCHEMA)
    op.create_index("idx_symbol_qualified_name", "symbol", ["qualified_name"], schema=SCHEMA)

    op.create_table(
        "import_decl",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "file_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.file.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "index_run_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{SCHEMA}.index_run.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("extract_import_id", sa.Text(), nullable=False),
        sa.Column("imported_path", sa.Text(), nullable=False),
        sa.Column("alias", sa.Text(), nullable=True),
        sa.Column("is_dot", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_blank", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.UniqueConstraint("file_id", "extract_import_id", name="uq_import_decl_file_extract_id"),
        schema=SCHEMA,
    )
    op.create_index("idx_import_decl_file_id", "import_decl", ["file_id"], schema=SCHEMA)


def downgrade() -> None:
    op.drop_index("idx_import_decl_file_id", table_name="import_decl", schema=SCHEMA)
    op.drop_table("import_decl", schema=SCHEMA)

    op.drop_index("idx_symbol_qualified_name", table_name="symbol", schema=SCHEMA)
    op.drop_index("idx_symbol_name", table_name="symbol", schema=SCHEMA)
    op.drop_index("idx_symbol_file_id", table_name="symbol", schema=SCHEMA)
    op.drop_table("symbol", schema=SCHEMA)

    op.drop_index("idx_file_index_run_id", table_name="file", schema=SCHEMA)
    op.drop_index("idx_file_repo_id", table_name="file", schema=SCHEMA)
    op.drop_table("file", schema=SCHEMA)

    op.drop_constraint("fk_repo_last_successful_index_run", "repo", schema=SCHEMA, type_="foreignkey")
    op.drop_index("idx_index_run_repo_id", table_name="index_run", schema=SCHEMA)
    op.drop_table("index_run", schema=SCHEMA)
    op.drop_table("repo", schema=SCHEMA)

    op.execute(sa.text(f"DROP TYPE IF EXISTS {SCHEMA}.symbol_kind"))
    op.execute(sa.text(f"DROP TYPE IF EXISTS {SCHEMA}.index_run_status"))
    op.execute(sa.text(f"DROP SCHEMA IF EXISTS {SCHEMA}"))
