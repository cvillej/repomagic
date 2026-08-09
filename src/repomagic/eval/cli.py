"""CLI entrypoint for eval harness."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

import typer
from rich.console import Console

from repomagic.eval.report import format_json, format_text
from repomagic.eval.runner import run_suite

app = typer.Typer(
    name="repomagic-eval",
    help="Run evaluation suite scoring against product fixtures.",
    no_args_is_help=True,
)
console = Console()


class OutputFormat(StrEnum):
    TEXT = "text"
    JSON = "json"


@app.command()
def run(
    suite: Path | None = typer.Option(None, "--suite", help="Path to suite.yaml"),
    case: str | None = typer.Option(None, "--case", help="Run a single case id"),
    format: OutputFormat = typer.Option(OutputFormat.TEXT, "--format"),
    output: Path | None = typer.Option(None, "--output", help="Write JSON report to file"),
    stop_on_control_miss: bool = typer.Option(
        True,
        "--stop-on-control-miss/--no-stop-on-control-miss",
    ),
) -> None:
    """Score ready-for-scoring cases and print a report."""
    report = run_suite(
        suite_path=suite,
        case_id=case,
        stop_on_control_miss=stop_on_control_miss,
    )
    if format == OutputFormat.JSON or output is not None:
        body = format_json(report)
        if output is not None:
            output.write_text(body + "\n", encoding="utf-8")
        if format == OutputFormat.JSON:
            console.print(body)
    else:
        console.print(format_text(report))

    if report.failed():
        raise typer.Exit(code=1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
