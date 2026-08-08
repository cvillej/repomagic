"""Apply reference Neo4j constraints and indexes from schema/graph/."""

from __future__ import annotations

from pathlib import Path

from neo4j import Session

from repomagic.config import find_repo_root

GRAPH_SCHEMA_DIR = find_repo_root() / "schema" / "graph"


def _load_cypher_statements(path: Path) -> list[str]:
    lines: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        lines.append(raw_line)
    text = "\n".join(lines)
    return [statement.strip() for statement in text.split(";") if statement.strip()]


def apply_graph_schema(session: Session, *, schema_dir: Path | None = None) -> None:
    """Apply reference constraints and indexes idempotently."""
    base = schema_dir or GRAPH_SCHEMA_DIR
    for filename in ("constraints.cypher", "indexes.cypher"):
        for statement in _load_cypher_statements(base / filename):
            session.run(statement)


__all__ = ["GRAPH_SCHEMA_DIR", "apply_graph_schema"]
