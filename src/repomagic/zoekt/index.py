"""Index local repositories into Zoekt shards for MCP search."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from repomagic.config import Settings, find_repo_root, get_settings
from repomagic.repos.collect import repo_path
from repomagic.zoekt.git import GitError, is_git_checkout, resolve_git_revision

ZOEKT_IMAGE = "ghcr.io/sourcegraph/zoekt"
FINGERPRINT_STORE_DIR = ".repomagic"
SKIP_BASENAMES = frozenset({".DS_Store"})
IndexMode = Literal["tree", "git"]


@dataclass(frozen=True)
class IndexResult:
    """Outcome of a Zoekt index attempt for one repo."""

    repo_name: str
    skipped: bool
    revision: str | None = None
    index_mode: IndexMode = "tree"


@dataclass(frozen=True)
class IndexMetadata:
    """Stored index metadata for skip-if-unchanged and default revision."""

    repo_name: str
    index_mode: IndexMode
    zoekt_name: str
    fingerprint: str | None = None
    revision: str | None = None


def zoekt_git_repo_name(repo_tree: Path) -> str:
    """Return the Zoekt repository name assigned by ``zoekt-git-index``."""
    return repo_tree.name


def resolve_zoekt_query_name(
    repo_key: str,
    *,
    index_dir: Path | None = None,
    repo_root: Path | None = None,
) -> str:
    """Return the Zoekt ``repo:…$`` name for a handle (stored metadata or heuristic)."""
    repo_name = zoekt_repo_name(repo_key, repo_root=repo_root)
    shard_dir = index_dir or resolve_index_dir(get_settings())
    metadata = load_stored_metadata(shard_dir, repo_name)
    if metadata is not None:
        return metadata.zoekt_name
    repo_tree = resolve_repo_tree(repo_key, repo_root=repo_root)
    if is_git_checkout(repo_tree):
        return zoekt_git_repo_name(repo_tree)
    return repo_name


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
    """Return the on-disk path for a repo's stored index metadata."""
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


def load_stored_metadata(index_dir: Path, repo_name: str) -> IndexMetadata | None:
    path = fingerprint_path(index_dir, repo_name)
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("repo_name") != repo_name:
        return None
    index_mode = payload.get("index_mode", "tree")
    if index_mode not in ("tree", "git"):
        index_mode = "tree"
    fingerprint = payload.get("fingerprint")
    revision = payload.get("revision")
    zoekt_name = payload.get("zoekt_name")
    if not isinstance(zoekt_name, str) or not zoekt_name:
        zoekt_name = repo_name
    return IndexMetadata(
        repo_name=repo_name,
        index_mode=index_mode,
        zoekt_name=zoekt_name,
        fingerprint=fingerprint if isinstance(fingerprint, str) else None,
        revision=revision if isinstance(revision, str) else None,
    )


def load_stored_fingerprint(index_dir: Path, repo_name: str) -> str | None:
    metadata = load_stored_metadata(index_dir, repo_name)
    if metadata is None:
        return None
    return metadata.fingerprint


def load_stored_revision(index_dir: Path, repo_name: str) -> str | None:
    metadata = load_stored_metadata(index_dir, repo_name)
    if metadata is None or metadata.index_mode != "git":
        return None
    return metadata.revision


def write_stored_metadata(
    index_dir: Path,
    *,
    repo_name: str,
    index_mode: IndexMode,
    zoekt_name: str,
    fingerprint: str | None = None,
    revision: str | None = None,
) -> None:
    path = fingerprint_path(index_dir, repo_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, str] = {
        "repo_name": repo_name,
        "index_mode": index_mode,
        "zoekt_name": zoekt_name,
    }
    if fingerprint is not None:
        payload["fingerprint"] = fingerprint
    if revision is not None:
        payload["revision"] = revision
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_stored_fingerprint(index_dir: Path, repo_name: str, fingerprint: str) -> None:
    write_stored_metadata(
        index_dir,
        repo_name=repo_name,
        index_mode="tree",
        zoekt_name=repo_name,
        fingerprint=fingerprint,
    )


def _write_repo_meta(repo_name: str, repo_tree: Path) -> Path:
    import tempfile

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


def _run_zoekt_git_index(
    *,
    repo_tree: Path,
    shard_dir: Path,
    revision: str,
    run_docker: Callable[[list[str]], None] | None = None,
) -> None:
    git_name = zoekt_git_repo_name(repo_tree)
    mount_path = f"/data/src/{git_name}"
    command = [
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "-v",
        f"{repo_tree}:{mount_path}:ro",
        "-v",
        f"{shard_dir}:/data/index",
        ZOEKT_IMAGE,
        "zoekt-git-index",
        "-index",
        "/data/index",
        "-branches",
        revision,
        mount_path,
    ]
    runner = run_docker if run_docker is not None else _default_run_docker
    runner(command)


def _default_run_docker(command: list[str]) -> None:
    subprocess.run(command, check=True, capture_output=True, text=True)


def index_repo(
    repo_key: str,
    *,
    settings: Settings | None = None,
    repo_root: Path | None = None,
    index_dir: Path | None = None,
    revision: str | None = None,
    run_docker: Callable[[list[str]], None] | None = None,
) -> IndexResult:
    """Build or refresh a Zoekt shard for ``repo_key``; skip docker when unchanged."""
    active_settings = settings or get_settings()
    repo_tree = resolve_repo_tree(repo_key, repo_root=repo_root)
    shard_dir = index_dir or resolve_index_dir(active_settings)
    repo_name = zoekt_repo_name(repo_key, repo_root=repo_root or find_repo_root())

    if is_git_checkout(repo_tree):
        try:
            target_revision = resolve_git_revision(repo_tree, revision)
        except GitError:
            raise
        stored = load_stored_metadata(shard_dir, repo_name)
        if (
            stored is not None
            and stored.index_mode == "git"
            and stored.revision == target_revision
        ):
            return IndexResult(
                repo_name=repo_name,
                skipped=True,
                revision=target_revision,
                index_mode="git",
            )
        _run_zoekt_git_index(
            repo_tree=repo_tree,
            shard_dir=shard_dir,
            revision=target_revision,
            run_docker=run_docker,
        )
        write_stored_metadata(
            shard_dir,
            repo_name=repo_name,
            index_mode="git",
            zoekt_name=zoekt_git_repo_name(repo_tree),
            revision=target_revision,
        )
        return IndexResult(
            repo_name=repo_name,
            skipped=False,
            revision=target_revision,
            index_mode="git",
        )

    if revision is not None:
        msg = "revision requires a git checkout with .git present"
        raise ValueError(msg)

    fingerprint = compute_tree_fingerprint(repo_tree)
    stored = load_stored_metadata(shard_dir, repo_name)
    if (
        stored is not None
        and stored.index_mode == "tree"
        and stored.fingerprint == fingerprint
    ):
        return IndexResult(repo_name=repo_name, skipped=True, index_mode="tree")

    _run_zoekt_index(
        repo_tree=repo_tree,
        shard_dir=shard_dir,
        repo_name=repo_name,
        run_docker=run_docker,
    )
    write_stored_metadata(
        shard_dir,
        repo_name=repo_name,
        index_mode="tree",
        zoekt_name=repo_name,
        fingerprint=fingerprint,
    )
    return IndexResult(repo_name=repo_name, skipped=False, index_mode="tree")


__all__ = [
    "FINGERPRINT_STORE_DIR",
    "IndexMetadata",
    "IndexMode",
    "IndexResult",
    "ZOEKT_IMAGE",
    "compute_tree_fingerprint",
    "fingerprint_path",
    "index_repo",
    "load_stored_fingerprint",
    "load_stored_metadata",
    "load_stored_revision",
    "resolve_index_dir",
    "resolve_zoekt_query_name",
    "resolve_repo_tree",
    "write_stored_fingerprint",
    "write_stored_metadata",
    "zoekt_git_repo_name",
    "zoekt_repo_name",
]
