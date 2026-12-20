"""Basic arithmetic tools: add, subtract, multiply, divide, modulo, power."""

import math
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from calculator_mcp.limits import MAX_ABS_VALUE, MAX_EXPONENT

ANNOTATIONS = ToolAnnotations(
    readOnlyHint=True,
    idempotentHint=True,
    destructiveHint=False,
    openWorldHint=False,
)

A = Annotated[float, Field(description="First number (absolute value at most 1e15).")]
B = Annotated[float, Field(description="Second number (absolute value at most 1e15).")]


def _check_inputs(*values: float) -> None:
    for v in values:
        if not math.isfinite(v):
            raise ToolError("Inputs must be finite numbers.")
        if abs(v) > MAX_ABS_VALUE:
            raise ToolError(
                f"Input magnitude exceeds the limit of {MAX_ABS_VALUE:g}. "
                "Use smaller numbers."
            )


def _check_result(result: float) -> float:
    if not math.isfinite(result):
        raise ToolError(
            "The result is not a finite number (overflow or undefined). "
            "Try different inputs."
        )
    return result


def register(mcp: FastMCP) -> None:
    """Register the arithmetic tools on ``mcp``."""

    @mcp.tool(annotations=ANNOTATIONS)
    def add(a: A, b: B) -> float:
        """Add two numbers. Call this to compute a + b. Returns the sum as a float."""
        _check_inputs(a, b)
        return _check_result(a + b)

    @mcp.tool(annotations=ANNOTATIONS)
    def subtract(a: A, b: B) -> float:
        """Subtract b from a. Call this to compute a - b. Returns the difference as a float."""
        _check_inputs(a, b)
        return _check_result(a - b)

    @mcp.tool(annotations=ANNOTATIONS)
    def multiply(a: A, b: B) -> float:
        """Multiply two numbers. Call this to compute a * b. Returns the product as a float."""
        _check_inputs(a, b)
        return _check_result(a * b)

    @mcp.tool(annotations=ANNOTATIONS)
    def divide(
        a: Annotated[float, Field(description="Dividend (absolute value at most 1e15).")],
        b: Annotated[float, Field(description="Divisor; must not be zero (absolute value at most 1e15).")],
    ) -> float:
        """Divide a by b. Call this to compute a / b. Returns the quotient as a float."""
        _check_inputs(a, b)
        if b == 0:
            raise ToolError("Division by zero is undefined. Provide a non-zero divisor.")
        return _check_result(a / b)

    @mcp.tool(annotations=ANNOTATIONS)
    def modulo(
        a: Annotated[float, Field(description="Dividend (absolute value at most 1e15).")],
        b: Annotated[float, Field(description="Divisor; must not be zero (absolute value at most 1e15).")],
    ) -> float:
        """Compute the remainder of a divided by b (a mod b). The result has the sign of b, like Python's % operator."""
        _check_inputs(a, b)
        if b == 0:
            raise ToolError("Modulo by zero is undefined. Provide a non-zero divisor.")
        return _check_result(a % b)

    @mcp.tool(annotations=ANNOTATIONS)
    def power(
        base: Annotated[float, Field(description="The base (absolute value at most 1e15).")],
        exponent: Annotated[float, Field(description="The exponent (absolute value at most 1000).")],
    ) -> float:
        """Raise base to the power of exponent. Call this to compute base ** exponent. Returns a float."""
        _check_inputs(base, exponent)
        if abs(exponent) > MAX_EXPONENT:
            raise ToolError(f"Exponent magnitude exceeds the limit of {MAX_EXPONENT:g}. Use a smaller exponent.")
        try:
            result = base**exponent
        except OverflowError:
            raise ToolError("The result is too large to represent. Try smaller inputs.") from None
        except ZeroDivisionError:
            raise ToolError("Zero cannot be raised to a negative power. Use a non-zero base.") from None
        if isinstance(result, complex):
            raise ToolError(
                "A negative base with a fractional exponent has no real result. "
                "Use a non-negative base or an integer exponent."
            )
        return _check_result(result)
