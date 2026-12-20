"""Expression tool: evaluate."""

from typing import Annotated

from fastmcp import FastMCP
from pydantic import Field

from calculator_mcp.evaluator import evaluate_expression
from calculator_mcp.limits import MAX_DEPTH, MAX_EXPRESSION_LENGTH, MAX_OPERATORS
from calculator_mcp.tools.arithmetic import ANNOTATIONS


def register(mcp: FastMCP) -> None:
    """Register the expression tools on ``mcp``."""

    @mcp.tool(annotations=ANNOTATIONS, timeout=2.0)
    def evaluate(
        expression: Annotated[
            str,
            Field(
                description=(
                    "Arithmetic expression, e.g. '(2 + 3) * 4 ** 2'. Allowed: numbers, "
                    "+ - * / // % **, unary + -, and parentheses. "
                    f"Max {MAX_EXPRESSION_LENGTH} characters, {MAX_OPERATORS} operators, "
                    f"nesting depth {MAX_DEPTH}. Numbers at most 1e15 in magnitude; "
                    "exponents at most 1000. Use ** (not ^) for powers."
                )
            ),
        ],
    ) -> float:
        """Safely evaluate an arithmetic expression and return the result as a float.

        Supports + - * / // % **, unary + -, and parentheses. No variables or functions.
        """
        return evaluate_expression(expression)
