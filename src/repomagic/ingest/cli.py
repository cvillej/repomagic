"""Operator CLI for dual-store ingest and Zoekt indexing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import click
from rich.console import Console

from repomagic.config import find_repo_root, get_settings
from repomagic.graph.db import create_neo4j_driver, reset_neo4j_driver_cache
from repomagic.graph.schema import apply_graph_schema
from repomagic.ingest.orchestrate import ingest_repo
from repomagic.inventory.db import inventory_session_scope
from repomagic.inventory.models import IndexRun
from repomagic.repos.collect import repo_path
from repomagic.zoekt.index import index_repo, resolve_index_dir

console = Console()


@dataclass(frozen=True)
class IngestSummary:
    repo_key: str
    local_path: str
    repo_id: int
    index_run_id: int
    files: int
    symbols: int
    edges: int
    zoekt_repo_name: str | None
    zoekt_index_dir: str | None
    zoekt_skipped: bool | None


def resolve_repo_inputs(repo: str, repo_root: Path | None) -> tuple[str, Path | None]:
    """Return repo_key and optional repo_root for ingest."""
    root = repo_root or find_repo_root()
    candidate = Path(repo)
    if candidate.is_absolute():
        if not candidate.is_dir():
            msg = f"Repo path does not exist: {candidate}"
            raise FileNotFoundError(msg)
        return str(candidate.resolve()), None

    keyed = (root / repo).resolve()
    if keyed.is_dir():
        return repo, root

    if candidate.is_dir():
        return str(candidate.resolve()), None

    msg = f"Repo path does not exist: {keyed}"
    raise FileNotFoundError(msg)


def run_ingest(
    repo: str,
    *,
    repo_root: Path | None = None,
    remote_url: str | None = None,
    skip_zoekt: bool = False,
) -> IngestSummary:
    """Run dual-store ingest and optional Zoekt indexing."""
    repo_key, effective_root = resolve_repo_inputs(repo, repo_root)
    local_path = str(repo_path(repo_key, repo_root=effective_root).resolve())
    settings = get_settings()

    driver = create_neo4j_driver()
    try:
        driver.verify_connectivity()
    except Exception as exc:
        msg = f"Neo4j not available: {exc}"
        raise RuntimeError(msg) from exc

    zoekt_name: str | None = None
    zoekt_dir: str | None = None
    zoekt_skipped: bool | None = None
    result_repo_id = 0
    result_index_run_id = 0
    stats: dict[str, int] = {}

    try:
        with driver.session() as neo4j_session:
            apply_graph_schema(neo4j_session)
            with inventory_session_scope(settings.database_url) as pg_session:
                ingest_result = ingest_repo(
                    repo_key,
                    repo_root=effective_root,
                    pg_session=pg_session,
                    neo4j_session=neo4j_session,
                    remote_url=remote_url,
                )
                result_repo_id = ingest_result.repo_id
                result_index_run_id = ingest_result.index_run_id
                index_run = pg_session.get(IndexRun, ingest_result.index_run_id)
                raw_stats = (index_run.stats if index_run is not None else None) or {}
                stats = {key: int(value) for key, value in raw_stats.items()}

        if not skip_zoekt:
            index_result = index_repo(
                repo_key,
                settings=settings,
                repo_root=effective_root,
            )
            zoekt_name = index_result.repo_name
            zoekt_skipped = index_result.skipped
            zoekt_dir = str(resolve_index_dir(settings))
    finally:
        driver.close()
        reset_neo4j_driver_cache()

    return IngestSummary(
        repo_key=repo_key,
        local_path=local_path,
        repo_id=result_repo_id,
        index_run_id=result_index_run_id,
        files=stats.get("files", 0),
        symbols=stats.get("symbols", 0),
        edges=stats.get("edges", 0),
        zoekt_repo_name=zoekt_name,
        zoekt_index_dir=zoekt_dir,
        zoekt_skipped=zoekt_skipped,
    )


def _print_summary(summary: IngestSummary) -> None:
    console.print(
        f"[green]Ingest succeeded[/green]  repo_id={summary.repo_id}  run={summary.index_run_id}"
    )
    console.print(f"  local_path: {summary.local_path}")
    console.print(f"  files={summary.files}  symbols={summary.symbols}  edges={summary.edges}")
    if summary.zoekt_repo_name is not None:
        if summary.zoekt_skipped:
            console.print(f"  zoekt: skipped (unchanged)  repo={summary.zoekt_repo_name}")
        else:
            console.print(f"  zoekt_repo: {summary.zoekt_repo_name}")
        console.print(f"  zoekt_index_dir: {summary.zoekt_index_dir}")


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("repo")
@click.option(
    "--repo-root",
    type=click.Path(path_type=Path),
    default=None,
    help="Repository root when repo is a key.",
)
@click.option(
    "--remote-url",
    default=None,
    help="Optional remote URL stored on inventory.repo.",
)
@click.option(
    "--skip-zoekt",
    is_flag=True,
    default=False,
    help="Dual-store ingest only; skip Zoekt indexing.",
)
def cli_entry(
    repo: str,
    repo_root: Path | None,
    remote_url: str | None,
    skip_zoekt: bool,
) -> None:
    """Index a checkout into Postgres, Neo4j, and optionally Zoekt."""
    try:
        summary = run_ingest(
            repo,
            repo_root=repo_root,
            remote_url=remote_url,
            skip_zoekt=skip_zoekt,
        )
    except FileNotFoundError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1) from exc
    except RuntimeError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1) from exc
    except Exception as exc:
        console.print(f"[red]Ingest failed:[/red] {exc}")
        raise SystemExit(1) from exc

    _print_summary(summary)


if __name__ == "__main__":
    cli_entry()
