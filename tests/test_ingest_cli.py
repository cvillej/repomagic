"""Tests for repomagic-ingest CLI (P6 scope 59)."""

from __future__ import annotations

from click.testing import CliRunner

from repomagic.config import find_repo_root
from repomagic.ingest.cli import IngestSummary, cli_entry, resolve_repo_inputs

CONTROL_REPO = "eval/fixtures/same-file-chain"
runner = CliRunner()


def test_resolve_repo_inputs_key() -> None:
    repo_key, repo_root = resolve_repo_inputs(CONTROL_REPO, None)
    assert repo_key == CONTROL_REPO
    assert repo_root == find_repo_root()


def test_resolve_repo_inputs_directory() -> None:
    root = find_repo_root()
    fixture = root / CONTROL_REPO
    repo_key, repo_root = resolve_repo_inputs(str(fixture.resolve()), None)
    assert repo_key == str(fixture.resolve())
    assert repo_root is None


def test_cli_success(monkeypatch) -> None:
    def fake_run_ingest(repo: str, **kwargs) -> IngestSummary:
        assert repo == CONTROL_REPO
        assert kwargs["skip_zoekt"] is True
        return IngestSummary(
            repo_key=CONTROL_REPO,
            local_path=str((find_repo_root() / CONTROL_REPO).resolve()),
            repo_id=1,
            index_run_id=2,
            files=1,
            symbols=3,
            edges=2,
            zoekt_repo_name=None,
            zoekt_index_dir=None,
            zoekt_skipped=None,
        )

    monkeypatch.setattr("repomagic.ingest.cli.run_ingest", fake_run_ingest)
    result = runner.invoke(cli_entry, [CONTROL_REPO, "--skip-zoekt"])
    assert result.exit_code == 0
    assert "Ingest succeeded" in result.output
    assert "repo_id=1" in result.output


def test_cli_missing_repo(monkeypatch) -> None:
    def fake_run_ingest(repo: str, **kwargs) -> IngestSummary:
        msg = f"Repo path does not exist: {repo}"
        raise FileNotFoundError(msg)

    monkeypatch.setattr("repomagic.ingest.cli.run_ingest", fake_run_ingest)
    result = runner.invoke(cli_entry, ["eval/fixtures/does-not-exist", "--skip-zoekt"])
    assert result.exit_code == 1
    assert "Error:" in result.output
