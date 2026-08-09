"""Golden checks: MCP tools/list inputSchema matches Pydantic contract models."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from repomagic.mcp.contract import CalleesRequest, CallersRequest, PathRequest, SymbolRef
from repomagic.mcp.inventory_contract import FindSymbolRequest, IndexStatus, ListIndexRunsRequest
from repomagic.mcp.server import mcp
from repomagic.stages.ir import Confidence, SymbolKind


async def _tool_input_schema(name: str) -> dict[str, Any]:
    tools = await mcp.list_tools()
    by_name = {tool.name: tool.input_schema for tool in tools}
    assert name in by_name, f"missing MCP tool {name!r}"
    return by_name[name]


def _resolve_ref(schema: dict[str, Any], ref: str) -> dict[str, Any]:
    if not ref.startswith("#/$defs/"):
        raise AssertionError(f"unexpected ref {ref!r}")
    key = ref.removeprefix("#/$defs/")
    resolved = schema["$defs"][key]
    assert isinstance(resolved, dict)
    return resolved


def _property_schema(tool_schema: dict[str, Any], field: str) -> dict[str, Any]:
    prop = tool_schema["properties"][field]
    ref = prop.get("$ref")
    if ref is not None:
        return _resolve_ref(tool_schema, ref)
    any_of = prop.get("anyOf")
    if any_of is not None:
        for option in any_of:
            if option.get("type") == "null":
                continue
            ref = option.get("$ref")
            if ref is not None:
                return _resolve_ref(tool_schema, ref)
    raise AssertionError(f"could not resolve schema for {field!r}: {prop!r}")


def _assert_symbol_ref_property(tool_schema: dict[str, Any], field: str) -> None:
    symbol_schema = _property_schema(tool_schema, field)
    assert symbol_schema.get("additionalProperties") is False
    assert symbol_schema.get("title") == "SymbolRef"
    model_schema = SymbolRef.model_json_schema(mode="serialization")
    assert symbol_schema["properties"].keys() == model_schema["properties"].keys()


def _assert_enum_property(
    tool_schema: dict[str, Any],
    field: str,
    *,
    enum_values: list[str],
) -> None:
    prop = tool_schema["properties"][field]
    ref = prop.get("$ref")
    if ref is not None:
        resolved = _resolve_ref(tool_schema, ref)
        assert resolved["enum"] == enum_values
        return
    any_of = prop.get("anyOf")
    assert any_of is not None
    non_null = [option for option in any_of if option.get("type") != "null"]
    assert len(non_null) == 1
    ref = non_null[0].get("$ref")
    assert ref is not None
    resolved = _resolve_ref(tool_schema, ref)
    assert resolved["enum"] == enum_values


@pytest.mark.parametrize(
    ("tool_name", "field"),
    [
        ("path", "entry"),
        ("callers", "symbol"),
        ("callees", "symbol"),
    ],
)
def test_structure_tools_advertise_strict_symbol_ref(tool_name: str, field: str) -> None:
    tool_schema = asyncio.run(_tool_input_schema(tool_name))
    _assert_symbol_ref_property(tool_schema, field)
    assert tool_schema["properties"][field].get("additionalProperties") is not True


@pytest.mark.parametrize("tool_name", ["callers", "callees"])
def test_structure_tools_advertise_confidence_enum(tool_name: str) -> None:
    tool_schema = asyncio.run(_tool_input_schema(tool_name))
    _assert_enum_property(
        tool_schema,
        "min_confidence",
        enum_values=[Confidence.CONFIDENT.value, Confidence.HYPOTHESIS.value],
    )


def test_find_symbol_advertises_symbol_kind_enum() -> None:
    tool_schema = asyncio.run(_tool_input_schema("find_symbol"))
    kinds_prop = tool_schema["properties"]["kinds"]
    items = kinds_prop["anyOf"][0]["items"]
    kind_schema = _resolve_ref(tool_schema, items["$ref"])
    assert kind_schema["enum"] == [kind.value for kind in SymbolKind]


def test_list_index_runs_advertises_index_status_enum() -> None:
    tool_schema = asyncio.run(_tool_input_schema("list_index_runs"))
    _assert_enum_property(
        tool_schema,
        "status",
        enum_values=[status.value for status in IndexStatus],
    )


@pytest.mark.parametrize(
    ("tool_name", "request_model"),
    [
        ("path", PathRequest),
        ("callers", CallersRequest),
        ("callees", CalleesRequest),
        ("find_symbol", FindSymbolRequest),
        ("list_index_runs", ListIndexRunsRequest),
    ],
)
def test_advertised_required_fields_match_request_models(
    tool_name: str,
    request_model: type,
) -> None:
    tool_schema = asyncio.run(_tool_input_schema(tool_name))
    model_schema = request_model.model_json_schema(mode="serialization")
    assert set(tool_schema["required"]) == set(model_schema["required"])
