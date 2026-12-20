"""FastMCP calculator server."""

import argparse

from fastmcp import FastMCP

from calculator_mcp.tools import advanced, arithmetic, expression

INSTRUCTIONS = (
    "A calculator. Use the arithmetic tools (add, subtract, multiply, divide, "
    "modulo, power), sqrt, and evaluate (for whole expressions) for exact numeric "
    "computation instead of doing math yourself."
)

mcp = FastMCP("Calculator", mask_error_details=True, instructions=INSTRUCTIONS)
arithmetic.register(mcp)
advanced.register(mcp)
expression.register(mcp)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="calculator-mcp")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.transport == "http":
        mcp.run(transport="http", host=args.host, port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
