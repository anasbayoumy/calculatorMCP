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


def check_inputs(*values: float) -> None:
    for v in values:
        if not math.isfinite(v):
            raise ToolError("Inputs must be finite numbers.")
        if abs(v) > MAX_ABS_VALUE:
            raise ToolError(
                f"Input magnitude exceeds the limit of {MAX_ABS_VALUE:g}. "
                "Use smaller numbers."
            )


def check_result(result: float) -> float:
    if not math.isfinite(result):
        raise ToolError(
            "The result is not a finite number (overflow or undefined). "
            "Try different inputs."
        )
    return result


# Checked operations: shared by the tools below and by the expression evaluator,
# so limits and error messages are identical everywhere.


def op_add(a: float, b: float) -> float:
    check_inputs(a, b)
    return check_result(a + b)


def op_subtract(a: float, b: float) -> float:
    check_inputs(a, b)
    return check_result(a - b)


def op_multiply(a: float, b: float) -> float:
    check_inputs(a, b)
    return check_result(a * b)


def op_divide(a: float, b: float) -> float:
    check_inputs(a, b)
    if b == 0:
        raise ToolError("Division by zero is undefined. Provide a non-zero divisor.")
    return check_result(a / b)


def op_modulo(a: float, b: float) -> float:
    check_inputs(a, b)
    if b == 0:
        raise ToolError("Modulo by zero is undefined. Provide a non-zero divisor.")
    return check_result(a % b)


def op_floordiv(a: float, b: float) -> float:
    check_inputs(a, b)
    if b == 0:
        raise ToolError("Division by zero is undefined. Provide a non-zero divisor.")
    return check_result(float(a // b))


def op_power(base: float, exponent: float) -> float:
    check_inputs(base, exponent)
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
    return check_result(result)


def register(mcp: FastMCP) -> None:
    """Register the arithmetic tools on ``mcp``."""

    @mcp.tool(annotations=ANNOTATIONS)
    def add(a: A, b: B) -> float:
        """Add two numbers. Call this to compute a + b. Returns the sum as a float."""
        return op_add(a, b)

    @mcp.tool(annotations=ANNOTATIONS)
    def subtract(a: A, b: B) -> float:
        """Subtract b from a. Call this to compute a - b. Returns the difference as a float."""
        return op_subtract(a, b)

    @mcp.tool(annotations=ANNOTATIONS)
    def multiply(a: A, b: B) -> float:
        """Multiply two numbers. Call this to compute a * b. Returns the product as a float."""
        return op_multiply(a, b)

    @mcp.tool(annotations=ANNOTATIONS)
    def divide(
        a: Annotated[float, Field(description="Dividend (absolute value at most 1e15).")],
        b: Annotated[float, Field(description="Divisor; must not be zero (absolute value at most 1e15).")],
    ) -> float:
        """Divide a by b. Call this to compute a / b. Returns the quotient as a float."""
        return op_divide(a, b)

    @mcp.tool(annotations=ANNOTATIONS)
    def modulo(
        a: Annotated[float, Field(description="Dividend (absolute value at most 1e15).")],
        b: Annotated[float, Field(description="Divisor; must not be zero (absolute value at most 1e15).")],
    ) -> float:
        """Compute the remainder of a divided by b (a mod b). The result has the sign of b, like Python's % operator."""
        return op_modulo(a, b)

    @mcp.tool(annotations=ANNOTATIONS)
    def power(
        base: Annotated[float, Field(description="The base (absolute value at most 1e15).")],
        exponent: Annotated[float, Field(description="The exponent (absolute value at most 1000).")],
    ) -> float:
        """Raise base to the power of exponent. Call this to compute base ** exponent. Returns a float."""
        return op_power(base, exponent)
