"""Production HTTP (ASGI) entry point: stateless Streamable HTTP under uvicorn."""

from typing import Any

import uvicorn
from fastmcp import FastMCP
from starlette.applications import Starlette

from calculator_mcp.config import Settings
from calculator_mcp.server import create_server


def http_app_kwargs(settings: Settings) -> dict[str, Any]:
    """The ``http_app()`` options for the production app (shared with tests)."""
    return dict(
        stateless_http=True,
        # "auto": http_app() does not know the bind address, so only localhost Host
        # values are accepted unless CALC_ALLOWED_HOSTS adds the public names
        # (fail closed; see README).
        host_origin_protection="auto",
        allowed_hosts=list(settings.allowed_hosts) or None,
        allowed_origins=list(settings.allowed_origins) or None,
        max_request_body_size=settings.max_request_bytes,
    )


def create_app(settings: Settings | None = None, server: FastMCP | None = None) -> Starlette:
    """Build the ASGI app (a factory so tests can pass their own settings)."""
    settings = settings or Settings.from_env()
    server = server or create_server(settings)
    return server.http_app(**http_app_kwargs(settings))


# Module-level app for `uvicorn calculator_mcp.asgi:app` / ASGI servers.
app = create_app()


def serve(host: str, port: int) -> None:
    # proxy_headers=False: uvicorn would otherwise rewrite request.client from
    # X-Forwarded-For for loopback peers, double-applying (or overriding) our own
    # CALC_TRUSTED_PROXY_HOPS handling in middleware.make_client_id_getter.
    uvicorn.run(app, host=host, port=port, proxy_headers=False, log_level="info")
