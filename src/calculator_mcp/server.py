"""FastMCP calculator server."""

import argparse

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from calculator_mcp.config import Settings
from calculator_mcp.middleware import install_middleware
from calculator_mcp.tools import advanced, arithmetic, expression

INSTRUCTIONS = (
    "A calculator. Use the arithmetic tools (add, subtract, multiply, divide, "
    "modulo, power), sqrt, and evaluate (for whole expressions) for exact numeric "
    "computation instead of doing math yourself."
)



def create_server(settings: Settings | None = None) -> FastMCP:
    """Build a server. Rate limits are per process (per replica)."""
    settings = settings or Settings.from_env()
    server = FastMCP("Calculator", mask_error_details=True, instructions=INSTRUCTIONS)
    arithmetic.register(server)
    advanced.register(server)
    expression.register(server)
    install_middleware(server, settings)

    # Custom routes bypass MCP middleware (rate limiting, logging) and any auth.
    @server.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    return server


mcp = create_server()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="calculator-mcp")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.transport == "http":
        from calculator_mcp.asgi import serve

        serve(args.host, args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
