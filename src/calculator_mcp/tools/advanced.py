"""Advanced math tools: sqrt."""

import math
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

from calculator_mcp.tools.arithmetic import ANNOTATIONS, check_inputs, check_result


def register(mcp: FastMCP) -> None:
    """Register the advanced tools on ``mcp``."""

    @mcp.tool(annotations=ANNOTATIONS)
    def sqrt(
        x: Annotated[float, Field(description="Non-negative number (at most 1e15).")],
    ) -> float:
        """Compute the square root of x. x must be non-negative. Returns a float."""
        check_inputs(x)
        if x < 0:
            raise ToolError("Square root of a negative number is not a real number. Provide x >= 0.")
        return check_result(math.sqrt(x))
