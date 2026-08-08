from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from repomagic.db import Base

SCHEMA = "inventory"


def _enum_values(enum_cls: type[enum.Enum]) -> list[str]:
    return [member.value for member in enum_cls]


class IndexRunStatus(str, enum.Enum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class SymbolKind(str, enum.Enum):
    FUNC = "func"
    METHOD = "method"
    TYPE = "type"
    VAR = "var"
    CONST = "const"
    OTHER = "other"


class Repo(Base):
    __tablename__ = "repo"
    __table_args__ = (
        UniqueConstraint("local_path", name="uq_repo_local_path"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    local_path: Mapped[str] = mapped_column(Text, nullable=False)
    remote_url: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    last_successful_index_run_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.index_run.id", ondelete="SET NULL"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    index_runs: Mapped[list[IndexRun]] = relationship(
        back_populates="repo",
        foreign_keys="IndexRun.repo_id",
    )
    files: Mapped[list[File]] = relationship(back_populates="repo")
    last_successful_index_run: Mapped[IndexRun | None] = relationship(
        foreign_keys=[last_successful_index_run_id],
    )


class IndexRun(Base):
    __tablename__ = "index_run"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    repo_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.repo.id", ondelete="CASCADE"),
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[IndexRunStatus] = mapped_column(
        Enum(
            IndexRunStatus,
            name="index_run_status",
            schema=SCHEMA,
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    error_message: Mapped[str | None] = mapped_column(Text)
    parse_version: Mapped[str | None] = mapped_column(Text)
    extract_version: Mapped[str | None] = mapped_column(Text)
    resolve_version: Mapped[str | None] = mapped_column(Text)
    stats: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    repo: Mapped[Repo] = relationship(
        back_populates="index_runs",
        foreign_keys=[repo_id],
    )
    files: Mapped[list[File]] = relationship(back_populates="index_run")
    symbols: Mapped[list[Symbol]] = relationship(back_populates="index_run")
    import_decls: Mapped[list[ImportDecl]] = relationship(back_populates="index_run")


class File(Base):
    __tablename__ = "file"
    __table_args__ = (
        UniqueConstraint("repo_id", "path", name="uq_file_repo_path"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    repo_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.repo.id", ondelete="CASCADE"),
        nullable=False,
    )
    path: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    mtime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    index_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.index_run.id", ondelete="CASCADE"),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    repo: Mapped[Repo] = relationship(back_populates="files")
    index_run: Mapped[IndexRun] = relationship(back_populates="files")
    symbols: Mapped[list[Symbol]] = relationship(back_populates="file")
    import_decls: Mapped[list[ImportDecl]] = relationship(back_populates="file")


class Symbol(Base):
    __tablename__ = "symbol"
    __table_args__ = (
        UniqueConstraint("file_id", "extract_symbol_id", name="uq_symbol_file_extract_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    file_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.file.id", ondelete="CASCADE"),
        nullable=False,
    )
    index_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.index_run.id", ondelete="CASCADE"),
        nullable=False,
    )
    extract_symbol_id: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[SymbolKind] = mapped_column(
        Enum(
            SymbolKind,
            name="symbol_kind",
            schema=SCHEMA,
            create_type=False,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    qualified_name: Mapped[str | None] = mapped_column(Text)
    package_path: Mapped[str | None] = mapped_column(Text)
    receiver: Mapped[str | None] = mapped_column(Text)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int | None] = mapped_column(Integer)
    parent_symbol_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.symbol.id", ondelete="SET NULL"),
    )

    file: Mapped[File] = relationship(back_populates="symbols")
    index_run: Mapped[IndexRun] = relationship(back_populates="symbols")
    parent_symbol: Mapped[Symbol | None] = relationship(
        remote_side="Symbol.id",
        foreign_keys=[parent_symbol_id],
    )


class ImportDecl(Base):
    __tablename__ = "import_decl"
    __table_args__ = (
        UniqueConstraint("file_id", "extract_import_id", name="uq_import_decl_file_extract_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    file_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.file.id", ondelete="CASCADE"),
        nullable=False,
    )
    index_run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{SCHEMA}.index_run.id", ondelete="CASCADE"),
        nullable=False,
    )
    extract_import_id: Mapped[str] = mapped_column(Text, nullable=False)
    imported_path: Mapped[str] = mapped_column(Text, nullable=False)
    alias: Mapped[str | None] = mapped_column(Text)
    is_dot: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_blank: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int | None] = mapped_column(Integer)

    file: Mapped[File] = relationship(back_populates="import_decls")
    index_run: Mapped[IndexRun] = relationship(back_populates="import_decls")
