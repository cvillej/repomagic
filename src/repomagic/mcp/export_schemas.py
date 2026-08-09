"""Export MCP request-model JSON Schema artifacts — docs/CONTRACT_SOT.md."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from repomagic.mcp.contract import CalleesRequest, CallersRequest, PathRequest
from repomagic.mcp.inventory_contract import (
    FindSymbolRequest,
    ListFilesRequest,
    ListImportsRequest,
    ListIndexRunsRequest,
    RepoInfoRequest,
)
from repomagic.mcp.zoekt_contract import ReadChunkRequest, SearchRequest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_DIR = REPO_ROOT / "schema" / "mcp"

MCP_REQUEST_MODELS: dict[str, type[BaseModel]] = {
    "structure_path_request.json": PathRequest,
    "structure_callers_request.json": CallersRequest,
    "structure_callees_request.json": CalleesRequest,
    "inventory_repo_info_request.json": RepoInfoRequest,
    "inventory_list_files_request.json": ListFilesRequest,
    "inventory_find_symbol_request.json": FindSymbolRequest,
    "inventory_list_imports_request.json": ListImportsRequest,
    "inventory_list_index_runs_request.json": ListIndexRunsRequest,
    "zoekt_search_request.json": SearchRequest,
    "zoekt_read_chunk_request.json": ReadChunkRequest,
}


def schema_for_model(model: type[BaseModel]) -> dict[str, Any]:
    """Return JSON Schema 2020-12 for a request model."""
    return model.model_json_schema(mode="serialization")


def export_schemas(*, output_dir: Path = SCHEMA_DIR) -> list[Path]:
    """Write all MCP request schemas; return paths written."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for filename, model in MCP_REQUEST_MODELS.items():
        path = output_dir / filename
        payload = schema_for_model(model)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        written.append(path)
    return written


def load_exported_schema(filename: str, *, schema_dir: Path = SCHEMA_DIR) -> dict[str, Any]:
    """Load a checked-in exported schema file."""
    return json.loads((schema_dir / filename).read_text(encoding="utf-8"))


def main() -> None:
    """CLI entry: regenerate schema/mcp/*.json from Pydantic request models."""
    paths = export_schemas()
    for path in paths:
        print(path.relative_to(REPO_ROOT))


if __name__ == "__main__":
    main()
