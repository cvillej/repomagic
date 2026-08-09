"""CLI for dev harness loop runs."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path

import typer
from rich.console import Console

from repomagic.harness.classify import classify_stop
from repomagic.harness.runs import (
    ValidationError,
    create_run_dir,
    load_run_artifacts,
    run_status,
    validate_run_dir,
    write_supervisor_from_classify,
)

app = typer.Typer(
    name="repomagic-harness",
    help="Dev harness loop: scaffold runs, validate artifacts, classify stops.",
    no_args_is_help=True,
)
console = Console()


class OutputFormat(StrEnum):
    TEXT = "text"
    JSON = "json"


@app.command("new-run")
def new_run(
    case: str = typer.Option(..., "--case", help="Suite case id"),
) -> None:
    """Create eval/harness/runs/<run_id>/ with meta.json."""
    run_dir = create_run_dir(case)
    console.print(str(run_dir))


@app.command("validate")
def validate(
    run_dir: Path = typer.Argument(..., help="Path to harness run directory"),
) -> None:
    """Validate artifact chain and supervisor stop_code."""
    try:
        supervisor = validate_run_dir(run_dir)
    except ValidationError as exc:
        console.print(f"[red]invalid[/red]: {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]valid[/green] stop_code={supervisor.stop_code.value}")


@app.command("status")
def status(
    run_dir: Path = typer.Argument(..., help="Path to harness run directory"),
    format: OutputFormat = typer.Option(OutputFormat.TEXT, "--format"),
) -> None:
    """Print run status (validate + summary)."""
    try:
        payload = run_status(run_dir)
    except ValidationError as exc:
        if format == OutputFormat.JSON:
            console.print(json.dumps({"valid": False, "error": str(exc)}, indent=2))
        else:
            console.print(f"[red]invalid[/red]: {exc}")
        raise typer.Exit(code=1) from exc

    if format == OutputFormat.JSON:
        console.print(json.dumps(payload, indent=2))
    else:
        console.print(
            f"case={payload['case_id']} stop={payload['stop_code']} "
            f"next={payload['next_role']}"
        )


@app.command("classify")
def classify(
    run_dir: Path = typer.Argument(..., help="Path to harness run directory"),
    write: bool = typer.Option(
        True,
        "--write/--no-write",
        help="Write supervisor.json from classification",
    ),
) -> None:
    """Classify stop from exploration + evaluation artifacts."""
    try:
        if write:
            supervisor = write_supervisor_from_classify(run_dir)
        else:
            _, exploration, _, evaluation, _ = load_run_artifacts(run_dir)
            supervisor = classify_stop(exploration, evaluation)
    except (ValidationError, FileNotFoundError, OSError) as exc:
        console.print(f"[red]error[/red]: {exc}")
        raise typer.Exit(code=1) from exc

    console.print(f"stop_code={supervisor.stop_code.value} rationale={supervisor.rationale}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
