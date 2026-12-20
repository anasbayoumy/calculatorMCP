"""Safety limits shared by all calculator tools."""

MAX_ABS_VALUE: float = 1e15
"""Largest absolute value accepted for any numeric input."""

MAX_EXPONENT: float = 1000
"""Largest absolute exponent accepted by ``power``."""

MAX_EXPRESSION_LENGTH: int = 200
"""Longest expression string accepted by ``evaluate``."""

MAX_OPERATORS: int = 50
"""Largest number of operators (binary and unary) in one expression."""

MAX_DEPTH: int = 20
"""Largest nesting depth (parentheses and operator tree) in one expression."""
