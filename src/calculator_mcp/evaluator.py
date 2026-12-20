"""Safe arithmetic expression evaluator.

Never uses ``eval``/``exec``/``compile``. The expression is parsed with
``ast.parse`` and walked with a strict node whitelist; every operation goes
through the checked functions in ``tools.arithmetic`` so limits are identical
to the individual tools.
"""

import ast
import warnings
from collections.abc import Callable

from fastmcp.exceptions import ToolError

from calculator_mcp.limits import MAX_DEPTH, MAX_EXPRESSION_LENGTH, MAX_OPERATORS
from calculator_mcp.tools.arithmetic import (
    check_inputs,
    op_add,
    op_divide,
    op_floordiv,
    op_modulo,
    op_multiply,
    op_power,
    op_subtract,
)

_ALLOWED = "Only numbers, + - * / // % ** and parentheses are allowed."

_BINOPS: dict[type, Callable[[float, float], float]] = {
    ast.Add: op_add,
    ast.Sub: op_subtract,
    ast.Mult: op_multiply,
    ast.Div: op_divide,
    ast.Mod: op_modulo,
    ast.Pow: op_power,
    ast.FloorDiv: op_floordiv,
}


def _paren_depth(expr: str) -> int:
    depth = peak = 0
    for ch in expr:
        if ch == "(":
            depth += 1
            peak = max(peak, depth)
        elif ch == ")":
            depth -= 1
    return peak


class _Evaluator:
    def __init__(self) -> None:
        self.operators = 0

    def eval(self, node: ast.AST, depth: int = 1) -> float:
        if depth > MAX_DEPTH:
            raise ToolError(f"Expression is nested too deeply (maximum depth {MAX_DEPTH}).")
        if isinstance(node, ast.Expression):
            return self.eval(node.body, depth)
        if isinstance(node, ast.Constant):
            v = node.value
            if type(v) not in (int, float):  # rejects bool, complex, str, bytes, None
                raise ToolError(_ALLOWED)
            try:
                f = float(v)
            except OverflowError:
                raise ToolError("Number is too large to represent.") from None
            check_inputs(f)
            return f
        if isinstance(node, ast.BinOp):
            func = _BINOPS.get(type(node.op))
            if func is None:
                if isinstance(node.op, ast.BitXor):
                    raise ToolError("'^' is not supported. Use '**' for powers.")
                raise ToolError(_ALLOWED)
            self._count()
            return func(self.eval(node.left, depth), self.eval(node.right, depth + 1))
        if isinstance(node, ast.UnaryOp):
            if not isinstance(node.op, (ast.UAdd, ast.USub)):
                raise ToolError(_ALLOWED)
            self._count()
            v = self.eval(node.operand, depth + 1)
            return -v if isinstance(node.op, ast.USub) else v
        raise ToolError(_ALLOWED)

    def _count(self) -> None:
        self.operators += 1
        if self.operators > MAX_OPERATORS:
            raise ToolError(f"Too many operators (maximum {MAX_OPERATORS}).")


def evaluate_expression(expr: str) -> float:
    if len(expr) > MAX_EXPRESSION_LENGTH:
        raise ToolError(f"Expression is too long (maximum {MAX_EXPRESSION_LENGTH} characters).")
    if not expr.strip():
        raise ToolError("Expression is empty. Provide an arithmetic expression.")
    if _paren_depth(expr) > MAX_DEPTH:
        raise ToolError(f"Expression is nested too deeply (maximum depth {MAX_DEPTH}).")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # e.g. "1if 1else 2" SyntaxWarning
            tree = ast.parse(expr.strip(), mode="eval")
    except SyntaxError:
        raise ToolError("Invalid expression syntax. " + _ALLOWED) from None
    except (RecursionError, MemoryError):
        raise ToolError("Expression is too complex.") from None
    except ValueError:
        raise ToolError("Expression contains invalid characters or numbers.") from None
    try:
        return _Evaluator().eval(tree)
    except RecursionError:
        raise ToolError("Expression is too complex.") from None
