"""What the API's strict mode demands of every tool."""

from typing import Any, cast

from resolvr.agent.prompts.system_prompt import SYSTEM_PROMPT
from resolvr.agent.tool_box import build_tool_box
from resolvr.domain.refund import RefundStatus

# The stores are only kept, never called, while the definitions are built.
TOOLS = build_tool_box(cast("Any", None), cast("Any", None), cast("Any", None)).definitions
UNSUPPORTED = {"minimum", "maximum", "minLength", "maxLength", "maxItems", "nullable", "default"}


def test_every_object_lists_all_its_fields_and_allows_no_others() -> None:
    objects = [part for tool in TOOLS for part in _parts(tool.input_schema) if _is_object(part)]
    assert len(objects) > len(TOOLS)
    for part in objects:
        assert part["additionalProperties"] is False
        assert set(part.get("required", [])) == set(part.get("properties", {}))


def test_no_schema_uses_an_unsupported_keyword() -> None:
    used = {key for tool in TOOLS for part in _parts(tool.input_schema) for key in part}
    assert not used & UNSUPPORTED


def test_the_customer_is_never_a_parameter() -> None:
    """BR-01: the model cannot even name another customer."""
    names = {name for tool in TOOLS for part in _parts(tool.input_schema) for name in part}
    assert not {name for name in names if "customer" in name}


def test_the_instructions_name_only_what_exists() -> None:
    known = {tool.name for tool in TOOLS} | {status.value for status in RefundStatus}
    named = {word.strip("`.,") for word in SYSTEM_PROMPT.split() if word.startswith("`")}
    assert {name for name in named if "_" in name} <= known


def _is_object(part: dict[str, Any]) -> bool:
    return part.get("type") == "object"


def _parts(schema: object) -> list[dict[str, Any]]:
    if isinstance(schema, dict):
        found = cast("dict[str, Any]", schema)
        return [found, *(part for value in found.values() for part in _parts(value))]
    if isinstance(schema, list):
        return [part for value in cast("list[object]", schema) for part in _parts(value)]
    return []
