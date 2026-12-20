import time

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from calculator_mcp.server import mcp


async def ev(expr):
    async with Client(mcp) as client:
        return (await client.call_tool("evaluate", {"expression": expr})).data


@pytest.mark.parametrize(
    "expr,expected",
    [
        ("1+2*3", 7),
        ("(1+2)*3", 9),
        ("2**3**2", 512),
        ("-2**2", -4),
        ("(-2)**2", 4),
        ("--3", 3),
        ("+3", 3),
        ("2**-1", 0.5),
        ("7//2", 3),
        ("-7//2", -4),
        ("7%3", 1),
        ("-7%3", 2),
        ("7/2", 3.5),
        ("  1 + 1  ", 2),
        ("1.5e3 + 0.5", 1500.5),
        ("2 * (3 + (4 - 1)) / 4", 3),
    ],
)
async def test_results(expr, expected):
    result = await ev(expr)
    assert isinstance(result, float)
    assert result == pytest.approx(expected)


ATTACKS = [
    "__import__('os')",
    "().__class__",
    "a+1",
    "abs(1)",
    "[1]",
    "1 if 1 else 2",
    "lambda: 1",
    "True+1",
    "1j",
    "'a'*9",
    "9**9**9",
    "10**1000",
    "1e400",
    "1" * 201,
    "(" * 25 + "1" + ")" * 25,
    "-" * 40 + "1",
    "+".join(["1"] * 60),
    "",
    "   ",
    "2^3",
    "1/0",
    "1//0",
    "1%0",
    "(-8)**(1/3)",
    "1 < 2",
    "1 and 2",
    "~1",
    "not 1",
    "1 << 2",
    "x := 1",
    "1;2",
    "1" * 100 + "**" + "9" * 50,
    "(1",
    "1 +",
    "\x00",
]


@pytest.mark.parametrize("expr", ATTACKS)
async def test_attacks_rejected_quickly(expr):
    async with Client(mcp) as client:
        start = time.perf_counter()
        with pytest.raises(ToolError):
            await client.call_tool("evaluate", {"expression": expr})
        res = await client.call_tool("evaluate", {"expression": expr}, raise_on_error=False)
        assert res.is_error
        assert time.perf_counter() - start < 1.0


async def test_caret_hint():
    with pytest.raises(ToolError, match=r"\*\*"):
        await ev("2^3")


async def test_depth_via_operator_tree_and_limits_boundary():
    assert await ev("(" * 20 + "1" + ")" * 20) == 1
    assert await ev("+".join(["1"] * 51)) == 51  # 50 operators
    with pytest.raises(ToolError, match="Too many operators"):
        await ev("+".join(["1"] * 52))


async def test_shared_limits_with_tools():
    with pytest.raises(ToolError, match="limit"):
        await ev("1e15+1e16")
    with pytest.raises(ToolError, match="Exponent"):
        await ev("2**1001")
