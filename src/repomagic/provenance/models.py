from __future__ import annotations

import enum
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from repomagic.db import Base

SCHEMA = "provenance"
INVENTORY_SCHEMA = "inventory"


def _enum_values(enum_cls: type[enum.Enum]) -> list[str]:
    return [member.value for member in enum_cls]


class EdgeConfidence(str, enum.Enum):
    CONFIDENT = "confident"
    HYPOTHESIS = "hypothesis"


class ResolutionMethod(str, enum.Enum):
    SAME_FILE_AST = "same_file_ast"
    IMPORT_RESOLVED = "import_resolved"
    NAME_HEURISTIC = "name_heuristic"
    UNRESOLVED = "unresolved"


class UnresolvedReason(str, enum.Enum):
    NO_CANDIDATE = "no_candidate"
    AMBIGUOUS = "ambiguous"
    FRAMEWORK_OPAQUE = "framework_opaque"
    OTHER = "other"


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (
        UniqueConstraint("index_run_id", "edge_id", name="uq_evidence_edge_per_run"),
        {"schema": SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=func.gen_random_uuid(),
    )
    edge_id: Mapped[str] = mapped_column(Text, nullable=False)
    repo_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{INVENTORY_SCHEMA}.repo.id", ondelete="CASCADE"),
        nullable=False,
    )
    index_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{INVENTORY_SCHEMA}.index_run.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_symbol_id: Mapped[str] = mapped_column(Text, nullable=False)
    to_symbol_id: Mapped[str] = mapped_column(Text, nullable=False)
    call_site_id: Mapped[str] = mapped_column(Text, nullable=False)
    import_id: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[EdgeConfidence] = mapped_column(
        Enum(
            EdgeConfidence,
            name="edge_confidence",
            schema=SCHEMA,
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    method: Mapped[ResolutionMethod] = mapped_column(
        Enum(
            ResolutionMethod,
            name="resolution_method",
            schema=SCHEMA,
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Unresolved(Base):
    __tablename__ = "unresolved"
    __table_args__ = (
        UniqueConstraint("index_run_id", "call_site_id", name="uq_unresolved_call_site_per_run"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    repo_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{INVENTORY_SCHEMA}.repo.id", ondelete="CASCADE"),
        nullable=False,
    )
    index_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{INVENTORY_SCHEMA}.index_run.id", ondelete="CASCADE"),
        nullable=False,
    )
    call_site_id: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[UnresolvedReason] = mapped_column(
        Enum(
            UnresolvedReason,
            name="unresolved_reason",
            schema=SCHEMA,
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    candidates_considered: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
