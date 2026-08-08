"""Provenance schema (3NF) from schema/provenance/reference.sql.

Revision ID: 004
Revises: 003
Create Date: 2026-08-08
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "provenance"
INVENTORY_SCHEMA = "inventory"


def upgrade() -> None:
    op.execute(sa.text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))

    edge_confidence = postgresql.ENUM(
        "confident",
        "hypothesis",
        name="edge_confidence",
        schema=SCHEMA,
        create_type=False,
    )
    resolution_method = postgresql.ENUM(
        "same_file_ast",
        "import_resolved",
        "name_heuristic",
        "unresolved",
        name="resolution_method",
        schema=SCHEMA,
        create_type=False,
    )
    unresolved_reason = postgresql.ENUM(
        "no_candidate",
        "ambiguous",
        "framework_opaque",
        "other",
        name="unresolved_reason",
        schema=SCHEMA,
        create_type=False,
    )

    op.execute(
        sa.text(
            f"CREATE TYPE {SCHEMA}.edge_confidence AS ENUM "
            "('confident', 'hypothesis')"
        )
    )
    op.execute(
        sa.text(
            f"CREATE TYPE {SCHEMA}.resolution_method AS ENUM "
            "('same_file_ast', 'import_resolved', 'name_heuristic', 'unresolved')"
        )
    )
    op.execute(
        sa.text(
            f"CREATE TYPE {SCHEMA}.unresolved_reason AS ENUM "
            "('no_candidate', 'ambiguous', 'framework_opaque', 'other')"
        )
    )

    op.create_table(
        "evidence",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("edge_id", sa.Text(), nullable=False),
        sa.Column(
            "repo_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{INVENTORY_SCHEMA}.repo.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "index_run_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{INVENTORY_SCHEMA}.index_run.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_symbol_id", sa.Text(), nullable=False),
        sa.Column("to_symbol_id", sa.Text(), nullable=False),
        sa.Column("call_site_id", sa.Text(), nullable=False),
        sa.Column("import_id", sa.Text(), nullable=True),
        sa.Column("confidence", edge_confidence, nullable=False),
        sa.Column("method", resolution_method, nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("index_run_id", "edge_id", name="uq_evidence_edge_per_run"),
        schema=SCHEMA,
    )
    op.create_index("idx_evidence_repo_id", "evidence", ["repo_id"], schema=SCHEMA)
    op.create_index("idx_evidence_index_run_id", "evidence", ["index_run_id"], schema=SCHEMA)
    op.create_index("idx_evidence_call_site_id", "evidence", ["call_site_id"], schema=SCHEMA)

    op.create_table(
        "unresolved",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "repo_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{INVENTORY_SCHEMA}.repo.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "index_run_id",
            sa.BigInteger(),
            sa.ForeignKey(f"{INVENTORY_SCHEMA}.index_run.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("call_site_id", sa.Text(), nullable=False),
        sa.Column("reason", unresolved_reason, nullable=False),
        sa.Column("candidates_considered", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "index_run_id",
            "call_site_id",
            name="uq_unresolved_call_site_per_run",
        ),
        schema=SCHEMA,
    )
    op.create_index("idx_unresolved_repo_id", "unresolved", ["repo_id"], schema=SCHEMA)
    op.create_index("idx_unresolved_index_run_id", "unresolved", ["index_run_id"], schema=SCHEMA)


def downgrade() -> None:
    op.drop_index("idx_unresolved_index_run_id", table_name="unresolved", schema=SCHEMA)
    op.drop_index("idx_unresolved_repo_id", table_name="unresolved", schema=SCHEMA)
    op.drop_table("unresolved", schema=SCHEMA)

    op.drop_index("idx_evidence_call_site_id", table_name="evidence", schema=SCHEMA)
    op.drop_index("idx_evidence_index_run_id", table_name="evidence", schema=SCHEMA)
    op.drop_index("idx_evidence_repo_id", table_name="evidence", schema=SCHEMA)
    op.drop_table("evidence", schema=SCHEMA)

    op.execute(sa.text(f"DROP TYPE IF EXISTS {SCHEMA}.unresolved_reason"))
    op.execute(sa.text(f"DROP TYPE IF EXISTS {SCHEMA}.resolution_method"))
    op.execute(sa.text(f"DROP TYPE IF EXISTS {SCHEMA}.edge_confidence"))
    op.execute(sa.text(f"DROP SCHEMA IF EXISTS {SCHEMA}"))
