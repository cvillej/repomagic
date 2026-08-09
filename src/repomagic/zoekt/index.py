"""Index local repositories into Zoekt shards for MCP search."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from repomagic.config import Settings, find_repo_root, get_settings
from repomagic.repos.collect import repo_path

ZOEKT_IMAGE = "ghcr.io/sourcegraph/zoekt"


def zoekt_repo_name(repo_key: str, *, repo_root: Path | None = None) -> str:
    """Return the stable Zoekt repository name for an MCP repo handle."""
    root = repo_root if repo_root is not None else find_repo_root()
    candidate = Path(repo_key)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(root).as_posix()
        except ValueError:
            return candidate.resolve().as_posix()
    return repo_key.rstrip("/")


def resolve_repo_tree(repo_key: str, *, repo_root: Path | None = None) -> Path:
    """Resolve a repo handle to an on-disk checkout directory."""
    root = repo_root if repo_root is not None else find_repo_root()
    resolved = repo_path(repo_key, repo_root=root).resolve()
    if not resolved.is_dir():
        msg = f"Repo path does not exist: {resolved}"
        raise FileNotFoundError(msg)
    return resolved


def resolve_index_dir(settings: Settings | None = None) -> Path:
    active_settings = settings or get_settings()
    index_dir = active_settings.zoekt_index_dir_path()
    index_dir.mkdir(parents=True, exist_ok=True)
    return index_dir


def _write_repo_meta(repo_name: str, repo_tree: Path) -> Path:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump(
            {
                "Name": repo_name,
                "URL": f"file://{repo_tree.as_posix()}",
            },
            handle,
        )
        return Path(handle.name)


def index_repo(
    repo_key: str,
    *,
    settings: Settings | None = None,
    repo_root: Path | None = None,
    index_dir: Path | None = None,
) -> str:
    """Build or refresh a Zoekt shard for ``repo_key``; return the indexed repo name."""
    active_settings = settings or get_settings()
    repo_tree = resolve_repo_tree(repo_key, repo_root=repo_root)
    shard_dir = index_dir or resolve_index_dir(active_settings)
    repo_name = zoekt_repo_name(repo_key, repo_root=repo_root or find_repo_root())
    meta_path = _write_repo_meta(repo_name, repo_tree)

    command = [
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "-v",
        f"{repo_tree}:/repo:ro",
        "-v",
        f"{shard_dir}:/data/index",
        "-v",
        f"{meta_path}:/meta.json:ro",
        ZOEKT_IMAGE,
        "zoekt-index",
        "-index",
        "/data/index",
        "-meta",
        "/meta.json",
        "/repo",
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    finally:
        meta_path.unlink(missing_ok=True)
    return repo_name


__all__ = ["ZOEKT_IMAGE", "index_repo", "resolve_index_dir", "resolve_repo_tree", "zoekt_repo_name"]
