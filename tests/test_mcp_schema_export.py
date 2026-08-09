"""Checked-in schema/mcp/*.json must match Pydantic request models."""

from __future__ import annotations

from repomagic.mcp.export_schemas import MCP_REQUEST_MODELS, load_exported_schema, schema_for_model


def test_exported_schemas_match_models() -> None:
    for filename, model in MCP_REQUEST_MODELS.items():
        exported = load_exported_schema(filename)
        expected = schema_for_model(model)
        assert exported == expected, filename
