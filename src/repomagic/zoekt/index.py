"""Index local repositories into Zoekt shards for MCP search."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from repomagic.config import Settings, find_repo_root, get_settings
from repomagic.repos.collect import repo_path

ZOEKT_IMAGE = "ghcr.io/sourcegraph/zoekt"
FINGERPRINT_STORE_DIR = ".repomagic"
SKIP_BASENAMES = frozenset({".DS_Store"})


@dataclass(frozen=True)
class IndexResult:
    """Outcome of a Zoekt index attempt for one repo."""

    repo_name: str
    skipped: bool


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


def fingerprint_path(index_dir: Path, repo_name: str) -> Path:
    """Return the on-disk path for a repo's stored tree fingerprint."""
    return index_dir / FINGERPRINT_STORE_DIR / f"{repo_name}.fingerprint.json"


def _should_skip_path(relative: Path) -> bool:
    if relative.name in SKIP_BASENAMES:
        return True
    return any(part == ".git" for part in relative.parts)


def compute_tree_fingerprint(repo_tree: Path) -> str:
    """Hash sorted relative file paths and contents for skip-if-unchanged."""
    digest = hashlib.sha256()
    repo_tree = repo_tree.resolve()
    for path in sorted(repo_tree.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(repo_tree)
        if _should_skip_path(relative):
            continue
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def load_stored_fingerprint(index_dir: Path, repo_name: str) -> str | None:
    path = fingerprint_path(index_dir, repo_name)
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("repo_name") != repo_name:
        return None
    fingerprint = payload.get("fingerprint")
    return fingerprint if isinstance(fingerprint, str) else None


def write_stored_fingerprint(index_dir: Path, repo_name: str, fingerprint: str) -> None:
    path = fingerprint_path(index_dir, repo_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"repo_name": repo_name, "fingerprint": fingerprint}, indent=2) + "\n",
        encoding="utf-8",
    )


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


def _run_zoekt_index(
    *,
    repo_tree: Path,
    shard_dir: Path,
    repo_name: str,
    run_docker: Callable[[list[str]], None] | None = None,
) -> None:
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
    runner = run_docker if run_docker is not None else _default_run_docker
    try:
        runner(command)
    finally:
        meta_path.unlink(missing_ok=True)


def _default_run_docker(command: list[str]) -> None:
    subprocess.run(command, check=True, capture_output=True, text=True)


def index_repo(
    repo_key: str,
    *,
    settings: Settings | None = None,
    repo_root: Path | None = None,
    index_dir: Path | None = None,
    run_docker: Callable[[list[str]], None] | None = None,
) -> IndexResult:
    """Build or refresh a Zoekt shard for ``repo_key``; skip docker when unchanged."""
    active_settings = settings or get_settings()
    repo_tree = resolve_repo_tree(repo_key, repo_root=repo_root)
    shard_dir = index_dir or resolve_index_dir(active_settings)
    repo_name = zoekt_repo_name(repo_key, repo_root=repo_root or find_repo_root())

    fingerprint = compute_tree_fingerprint(repo_tree)
    stored = load_stored_fingerprint(shard_dir, repo_name)
    if stored == fingerprint:
        return IndexResult(repo_name=repo_name, skipped=True)

    _run_zoekt_index(
        repo_tree=repo_tree,
        shard_dir=shard_dir,
        repo_name=repo_name,
        run_docker=run_docker,
    )
    write_stored_fingerprint(shard_dir, repo_name, fingerprint)
    return IndexResult(repo_name=repo_name, skipped=False)


__all__ = [
    "FINGERPRINT_STORE_DIR",
    "IndexResult",
    "ZOEKT_IMAGE",
    "compute_tree_fingerprint",
    "fingerprint_path",
    "index_repo",
    "load_stored_fingerprint",
    "resolve_index_dir",
    "resolve_repo_tree",
    "write_stored_fingerprint",
    "zoekt_repo_name",
]
