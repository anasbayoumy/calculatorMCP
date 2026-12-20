import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from calculator_mcp.server import mcp
from calculator_mcp.tools import arithmetic

TOOLS = {"add", "subtract", "multiply", "divide", "modulo", "power", "sqrt", "evaluate"}


async def call(name, args):
    async with Client(mcp) as client:
        return (await client.call_tool(name, args)).data


@pytest.mark.parametrize(
    "name,args,expected",
    [
        ("add", {"a": 2, "b": 3}, 5),
        ("add", {"a": 0.5, "b": 0.25}, 0.75),
        ("subtract", {"a": 2, "b": 5}, -3),
        ("multiply", {"a": 4, "b": 2.5}, 10),
        ("divide", {"a": 7, "b": 2}, 3.5),
        ("modulo", {"a": 7, "b": 3}, 1),
        ("modulo", {"a": -7, "b": 3}, 2),
        ("power", {"base": 0, "exponent": 0}, 1),
        ("power", {"base": 2, "exponent": 10}, 1024),
        ("power", {"base": 4, "exponent": 0.5}, 2),
        ("power", {"base": 2, "exponent": -1}, 0.5),
    ],
)
async def test_results(name, args, expected):
    assert await call(name, args) == pytest.approx(expected)


async def test_string_coercion():
    assert await call("add", {"a": "10", "b": 5}) == 15


@pytest.mark.parametrize(
    "name,args,fragment",
    [
        ("divide", {"a": 1, "b": 0}, "zero"),
        ("modulo", {"a": 1, "b": 0}, "zero"),
        ("add", {"a": 1e16, "b": 1}, "limit"),
        ("multiply", {"a": 1, "b": -1e16}, "limit"),
        ("power", {"base": 2, "exponent": 1001}, "Exponent"),
        ("power", {"base": 10, "exponent": 400}, "too large"),
        ("power", {"base": 1e15, "exponent": 1000}, "too large"),
        ("power", {"base": -8, "exponent": 0.5}, "real result"),
        ("power", {"base": 0, "exponent": -1}, "Zero"),
        ("multiply", {"a": 1e15, "b": 1e15}, None),  # finite: allowed
    ],
)
async def test_errors(name, args, fragment):
    async with Client(mcp) as client:
        if fragment is None:
            await client.call_tool(name, args)
            return
        with pytest.raises(ToolError, match=fragment):
            await client.call_tool(name, args)
        res = await client.call_tool(name, args, raise_on_error=False)
        assert res.is_error


async def test_list_tools_metadata():
    async with Client(mcp) as client:
        tools = await client.list_tools()
    assert {t.name for t in tools} == TOOLS
    for t in tools:
        assert t.annotations.read_only_hint is True
        assert t.annotations.idempotent_hint is True
        assert t.annotations.destructive_hint is False
        assert t.annotations.open_world_hint is False
        props = t.input_schema["properties"]
        assert props and all(p.get("description") for p in props.values())


async def test_unexpected_exception_is_masked():
    server = FastMCP("Test", mask_error_details=True)
    arithmetic.register(server)

    @server.tool
    def boom() -> str:
        raise RuntimeError("secret internal detail")

    async with Client(server) as client:
        with pytest.raises(ToolError) as exc:
            await client.call_tool("boom", {})
    assert "secret internal detail" not in str(exc.value)


@pytest.mark.parametrize("bad", ["nan", "inf", "-inf"])
@pytest.mark.parametrize("name", ["add", "divide", "modulo", "power"])
async def test_non_finite_inputs_rejected(name, bad):
    args = {"base": bad, "exponent": 2} if name == "power" else {"a": bad, "b": 2}
    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool(name, args)


async def test_non_finite_second_arg_rejected():
    async with Client(mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("add", {"a": 1, "b": "nan"})
        with pytest.raises(ToolError):
            await client.call_tool("power", {"base": 2, "exponent": "inf"})


async def test_limits_boundaries():
    assert await call("add", {"a": 1e15, "b": 0}) == 1e15
    assert await call("add", {"a": -1e15, "b": 0}) == -1e15
    assert await call("power", {"base": 1, "exponent": 1000}) == 1.0
    assert await call("power", {"base": 1, "exponent": -1000}) == 1.0
    async with Client(mcp) as client:
        with pytest.raises(ToolError, match="limit"):
            await client.call_tool("add", {"a": 1e15 * (1 + 1e-15), "b": 0})
        with pytest.raises(ToolError, match="Exponent"):
            await client.call_tool("power", {"base": 1, "exponent": 1000.0001})
        with pytest.raises(ToolError, match="Exponent"):
            await client.call_tool("power", {"base": 1, "exponent": -1001})


@pytest.mark.parametrize("name", ["divide", "modulo"])
async def test_negative_zero_divisor(name):
    async with Client(mcp) as client:
        with pytest.raises(ToolError, match="zero"):
            await client.call_tool(name, {"a": 1, "b": -0.0})


@pytest.mark.parametrize(
    "a,b", [(7, -3), (-7, -3), (7.5, 2.5), (7.5, 2), (-7.5, 2.5), (5.5, -2.5), (1, 0.3)]
)
async def test_modulo_python_semantics(a, b):
    assert await call("modulo", {"a": a, "b": b}) == pytest.approx(a % b)


async def test_exact_values():
    assert await call("multiply", {"a": 1e15, "b": 1e15}) == 1e30
    assert await call("power", {"base": -8, "exponent": 3}) == -512.0
    async with Client(mcp) as client:
        with pytest.raises(ToolError, match="Zero cannot be raised"):
            await client.call_tool("power", {"base": 0, "exponent": -1})


def test_main_argument_parsing(monkeypatch):
    from unittest.mock import MagicMock

    from calculator_mcp import asgi, server

    run = MagicMock()
    monkeypatch.setattr(server.mcp, "run", run)
    serve = MagicMock()
    monkeypatch.setattr(asgi, "serve", serve)
    server.main([])
    run.assert_called_once_with()
    server.main(["--transport", "http", "--host", "0.0.0.0", "--port", "9000"])
    serve.assert_called_once_with("0.0.0.0", 9000)
    run.assert_called_once_with()  # stdio run was not called again for http
    with pytest.raises(SystemExit):
        server.main(["--transport", "bogus"])
