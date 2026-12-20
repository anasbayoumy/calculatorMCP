import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from calculator_mcp.server import mcp

ALL_TOOLS = {"add", "subtract", "multiply", "divide", "modulo", "power", "sqrt", "evaluate"}


@pytest.mark.parametrize("x,expected", [(0, 0), (1, 1), (4, 2), (2, 2**0.5), (0.25, 0.5), (1e15, 1e15**0.5)])
async def test_sqrt(x, expected):
    async with Client(mcp) as client:
        assert (await client.call_tool("sqrt", {"x": x})).data == pytest.approx(expected)


@pytest.mark.parametrize(
    "x,fragment",
    [(-1, "negative"), (-0.0001, "negative"), (1e16, "limit"), (-1e16, "limit"), ("nan", "finite"), ("inf", "finite")],
)
async def test_sqrt_errors(x, fragment):
    async with Client(mcp) as client:
        with pytest.raises(ToolError, match=fragment):
            await client.call_tool("sqrt", {"x": x})


async def test_all_tools_listed_with_annotations():
    async with Client(mcp) as client:
        tools = await client.list_tools()
    assert len(tools) == 8
    assert {t.name for t in tools} == ALL_TOOLS
    for t in tools:
        assert t.annotations.read_only_hint is True
        assert t.annotations.idempotent_hint is True
        assert t.annotations.destructive_hint is False
        assert t.annotations.open_world_hint is False
        props = t.input_schema["properties"]
        assert props and all(p.get("description") for p in props.values())
