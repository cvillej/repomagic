"""Zoekt-backed MCP search queries — docs/ZOEKT_MCP_CONTRACT.md."""

from __future__ import annotations

import base64
import re
import urllib.error
from typing import Any

from repomagic.config import get_settings
from repomagic.mcp.zoekt_contract import (
    ReadChunkRequest,
    ReadChunkResult,
    SearchHit,
    SearchRequest,
    SearchResult,
)
from repomagic.repos.collect import repo_path
from repomagic.stages.ir import Location
from repomagic.zoekt.client import ZoektClient
from repomagic.zoekt.git import GitError, is_git_checkout, read_file_at_revision, resolve_git_revision
from repomagic.zoekt.index import (
    load_stored_revision,
    resolve_index_dir,
    resolve_repo_tree,
    resolve_zoekt_query_name,
    zoekt_repo_name,
)

# MCP / harness HITL codes (docs/P12_ZOEKT_HARDENING.md)
ERROR_REPO_NOT_FOUND = "repo_not_found"
ERROR_NOT_INDEXED = "not_indexed"
ERROR_ZOEKT_UNAVAILABLE = "zoekt_unavailable"
ERROR_ZOEKT_REQUEST_FAILED = "zoekt_request_failed"
ERROR_FILE_NOT_FOUND = "file_not_found"
ERROR_REVISION_NOT_AVAILABLE = "revision_not_available"
ERROR_INVALID_REVISION = "invalid_revision"


def _decode_zoekt_bytes(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            decoded = base64.b64decode(value, validate=True)
        except Exception:
            return value
        try:
            return decoded.decode("utf-8")
        except UnicodeDecodeError:
            return decoded.decode("utf-8", errors="replace")
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
    return str(value)


def _extract_symbol(snippet: str) -> str | None:
    match = re.search(r"(?:func\s+(?:\([^)]*\)\s*)?(\w+)|(?:type|var|const)\s+(\w+))", snippet)
    if match is None:
        return None
    return match.group(1) or match.group(2)


def resolve_search_revision(
    repo_tree: Path,
    repo_name: str,
    *,
    requested_revision: str | None,
) -> tuple[str | None, str | None]:
    """Return (resolved_revision, error_code) for search/read."""
    index_dir = resolve_index_dir(get_settings())
    stored_revision = load_stored_revision(index_dir, repo_name)

    if requested_revision is not None:
        if not is_git_checkout(repo_tree):
            return None, ERROR_REVISION_NOT_AVAILABLE
        try:
            return resolve_git_revision(repo_tree, requested_revision), None
        except GitError:
            return None, ERROR_INVALID_REVISION

    if stored_revision is not None:
        return stored_revision, None

    return None, None


def build_zoekt_query(
    request: SearchRequest,
    repo_names: list[str],
    *,
    revision: str | None = None,
) -> str:
    """Translate an MCP search request into a Zoekt query string."""
    if not repo_names:
        msg = "At least one Zoekt repo name is required."
        raise ValueError(msg)

    user_query = request.query.strip()
    parts: list[str] = []

    if request.case_sensitive:
        parts.append("case:yes")

    if revision is not None:
        parts.append(f"branch:{revision}")

    if user_query.startswith("regex:"):
        parts.append(user_query)
    else:
        lowered = user_query.lower()
        has_field = any(
            token in lowered
            for token in ("file:", "f:", "lang:", "regex:", "content:", "c:", "sym:", "branch:", "b:")
        )
        if has_field:
            parts.append(user_query)
        elif user_query:
            escaped = user_query.replace('"', '\\"')
            parts.append(f'content:"{escaped}"')

    if len(repo_names) == 1:
        parts.append(f"repo:{repo_names[0]}$")
    else:
        or_parts = " or ".join(f"repo:{name}$" for name in repo_names)
        parts.append(f"({or_parts})")
    return " ".join(part for part in parts if part)


def repo_is_indexed(client: ZoektClient, repo_name: str) -> bool:
    response = client.list_repos(f"repo:{repo_name}$")
    repo_list = response.get("List", {}).get("Repos")
    if not isinstance(repo_list, list):
        return False
    return any(
        isinstance(entry, dict)
        and isinstance(entry.get("Repository"), dict)
        and entry["Repository"].get("Name") == repo_name
        for entry in repo_list
    )


def _zoekt_transport_error(exc: BaseException) -> str:
    if isinstance(exc, (urllib.error.URLError, TimeoutError, OSError, ConnectionError)):
        return ERROR_ZOEKT_UNAVAILABLE
    return ERROR_ZOEKT_REQUEST_FAILED


def _line_snippet(line_match: dict[str, Any]) -> str:
    line = _decode_zoekt_bytes(line_match.get("Line"))
    return line.rstrip("\n")


def _zoekt_repository_name(file_match: dict[str, Any]) -> str | None:
    repo_field = file_match.get("Repository")
    if isinstance(repo_field, str):
        return repo_field
    if isinstance(repo_field, dict):
        name = repo_field.get("Name")
        if isinstance(name, str):
            return name
    return None


def _resolve_hit_repo(
    file_match: dict[str, Any],
    *,
    repo_name_to_handle: dict[str, str],
    fallback_repo: str | None,
) -> str | None:
    zoekt_name = _zoekt_repository_name(file_match)
    if zoekt_name is not None:
        mapped = repo_name_to_handle.get(zoekt_name)
        if mapped is not None:
            return mapped
    if fallback_repo is not None:
        return fallback_repo
    if len(repo_name_to_handle) == 1:
        return next(iter(repo_name_to_handle.values()))
    return None


def _parse_search_hits(
    payload: dict[str, Any],
    *,
    repo_name_to_handle: dict[str, str],
    fallback_repo: str | None = None,
    limit: int,
    revision: str | None = None,
) -> list[SearchHit]:
    result = payload.get("Result")
    files = result.get("Files") if isinstance(result, dict) else payload.get("Files")
    if not isinstance(files, list):
        return []

    hits: list[SearchHit] = []
    for file_match in files:
        if not isinstance(file_match, dict):
            continue
        file_name = file_match.get("FileName") or file_match.get("File")
        if not isinstance(file_name, str):
            continue
        hit_repo = _resolve_hit_repo(
            file_match,
            repo_name_to_handle=repo_name_to_handle,
            fallback_repo=fallback_repo,
        )
        if hit_repo is None:
            continue
        file_score = file_match.get("Score")
        line_matches = file_match.get("LineMatches")
        if not isinstance(line_matches, list):
            continue
        for line_match in line_matches:
            if not isinstance(line_match, dict):
                continue
            line_number = line_match.get("LineNumber")
            if not isinstance(line_number, int):
                continue
            snippet = _line_snippet(line_match)
            symbol = _extract_symbol(snippet)
            line_score = line_match.get("Score")
            score = line_score if isinstance(line_score, (int, float)) else file_score
            hits.append(
                SearchHit(
                    repo=hit_repo,
                    revision=revision,
                    location=Location(
                        file=file_name,
                        start_line=line_number,
                        end_line=line_number,
                        symbol=symbol,
                    ),
                    snippet=snippet,
                    score=float(score) if isinstance(score, (int, float)) else None,
                )
            )
    hits.sort(
        key=lambda hit: (
            -(hit.score or 0.0),
            hit.location.file,
            hit.location.start_line,
        )
    )
    return hits[:limit]


def query_search(client: ZoektClient, request: SearchRequest) -> SearchResult:
    handles = [request.repo] if request.repo is not None else list(request.repos or [])

    for handle in handles:
        try:
            resolve_repo_tree(handle)
        except FileNotFoundError:
            return SearchResult(found=False, error=ERROR_REPO_NOT_FOUND)

    if request.revision is not None:
        if len(handles) != 1:
            return SearchResult(found=False, error=ERROR_REVISION_NOT_AVAILABLE)
        try:
            repo_tree = resolve_repo_tree(handles[0])
        except FileNotFoundError:
            return SearchResult(found=False, error=ERROR_REPO_NOT_FOUND)
        resolved_revision, revision_error = resolve_search_revision(
            repo_tree,
            zoekt_repo_name(handles[0]),
            requested_revision=request.revision,
        )
        if revision_error is not None:
            return SearchResult(found=False, error=revision_error)
    else:
        resolved_revision = None
        if len(handles) == 1:
            try:
                repo_tree = resolve_repo_tree(handles[0])
                resolved_revision, revision_error = resolve_search_revision(
                    repo_tree,
                    zoekt_repo_name(handles[0]),
                    requested_revision=None,
                )
                if revision_error is not None:
                    return SearchResult(found=False, error=revision_error)
            except FileNotFoundError:
                return SearchResult(found=False, error=ERROR_REPO_NOT_FOUND)

    if not client.is_available():
        return SearchResult(found=False, error=ERROR_ZOEKT_UNAVAILABLE)

    repo_name_to_handle: dict[str, str] = {}
    for handle in handles:
        zoekt_name = resolve_zoekt_query_name(handle)
        repo_name_to_handle[zoekt_name] = handle
        try:
            indexed = repo_is_indexed(client, zoekt_name)
        except Exception as exc:  # noqa: BLE001 — surface as HITL code
            return SearchResult(found=False, error=_zoekt_transport_error(exc))
        if not indexed:
            return SearchResult(found=False, error=ERROR_NOT_INDEXED)

    zoekt_query = build_zoekt_query(
        request,
        list(repo_name_to_handle.keys()),
        revision=resolved_revision,
    )
    try:
        response = client.search(
            zoekt_query,
            opts={"TotalMaxMatchCount": request.limit},
        )
    except Exception as exc:  # noqa: BLE001 — surface as HITL code
        return SearchResult(found=False, error=_zoekt_transport_error(exc))

    fallback_repo = handles[0] if len(handles) == 1 else None
    hits = _parse_search_hits(
        response,
        repo_name_to_handle=repo_name_to_handle,
        fallback_repo=fallback_repo,
        limit=request.limit,
        revision=resolved_revision,
    )
    return SearchResult(found=True, hits=hits)


def _read_chunk_from_text(
    *,
    file_path: str,
    text: str,
    request: ReadChunkRequest,
) -> ReadChunkResult:
    if text == "":
        lines: list[str] = []
    else:
        lines = text.splitlines(keepends=True)

    total_lines = len(lines)
    if total_lines == 0:
        return ReadChunkResult(
            found=True,
            location=Location(file=file_path, start_line=1, end_line=1),
            content="",
            truncated=False,
        )

    if request.end_line is not None:
        start_line = request.start_line
        end_line = request.end_line
    else:
        start_line = request.start_line - request.context_lines
        end_line = request.start_line + request.context_lines

    start_line = max(1, start_line)
    end_line = min(total_lines, end_line)
    if end_line < start_line:
        end_line = start_line

    chunk = "".join(lines[start_line - 1 : end_line])
    truncated = False
    encoded = chunk.encode("utf-8")
    if len(encoded) > request.max_bytes:
        chunk = encoded[: request.max_bytes].decode("utf-8", errors="ignore")
        truncated = True

    return ReadChunkResult(
        found=True,
        location=Location(
            file=file_path,
            start_line=start_line,
            end_line=end_line,
        ),
        content=chunk,
        truncated=truncated,
    )


def query_read_chunk(request: ReadChunkRequest) -> ReadChunkResult:
    try:
        repo_root = repo_path(request.repo)
    except FileNotFoundError:
        return ReadChunkResult(found=False, error=ERROR_REPO_NOT_FOUND)

    if not repo_root.is_dir():
        return ReadChunkResult(found=False, error=ERROR_REPO_NOT_FOUND)

    repo_name = zoekt_repo_name(request.repo)
    resolved_revision, revision_error = resolve_search_revision(
        repo_root,
        repo_name,
        requested_revision=request.revision,
    )
    if revision_error is not None:
        return ReadChunkResult(found=False, error=revision_error)

    if resolved_revision is not None:
        try:
            text = read_file_at_revision(repo_root, resolved_revision, request.file)
        except FileNotFoundError:
            return ReadChunkResult(found=False, error=ERROR_FILE_NOT_FOUND)
        except GitError:
            return ReadChunkResult(found=False, error=ERROR_INVALID_REVISION)
        return _read_chunk_from_text(file_path=request.file, text=text, request=request)

    if request.revision is not None:
        return ReadChunkResult(found=False, error=ERROR_REVISION_NOT_AVAILABLE)

    file_path = repo_root / request.file
    if not file_path.is_file():
        return ReadChunkResult(found=False, error=ERROR_FILE_NOT_FOUND)

    text = file_path.read_text(encoding="utf-8", errors="replace")
    return _read_chunk_from_text(file_path=request.file, text=text, request=request)


__all__ = [
    "ERROR_FILE_NOT_FOUND",
    "ERROR_INVALID_REVISION",
    "ERROR_NOT_INDEXED",
    "ERROR_REPO_NOT_FOUND",
    "ERROR_REVISION_NOT_AVAILABLE",
    "ERROR_ZOEKT_REQUEST_FAILED",
    "ERROR_ZOEKT_UNAVAILABLE",
    "build_zoekt_query",
    "query_read_chunk",
    "query_search",
    "repo_is_indexed",
    "resolve_search_revision",
]
