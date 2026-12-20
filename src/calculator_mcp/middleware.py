"""Middleware wiring: usage metrics, logging, rate limiting and response limiting."""

import ipaddress
import logging
import sys

from fastmcp import FastMCP
from fastmcp.server.dependencies import get_http_request
from fastmcp.server.middleware import MiddlewareContext
from fastmcp.server.middleware.logging import LoggingMiddleware, StructuredLoggingMiddleware
from fastmcp.server.middleware.rate_limiting import RateLimitingMiddleware
from fastmcp.server.middleware.response_limiting import ResponseLimitingMiddleware
from fastmcp.server.middleware.usage import UsageMiddleware

from calculator_mcp.config import Settings

LOCAL_CLIENT = "local"

# ResponseLimitingMiddleware strips output_schema from every tool it covers, and
# every calculator result is a single float (evaluate input is capped at 200
# chars), so it covers NO tools today. It stays wired for future text-returning
# tools: add their names here.
RESPONSE_LIMITED_TOOLS: list[str] = []


def _normalize_ip(value: str) -> str | None:
    """Canonical text form of an IP (so equivalent IPv6 spellings share a bucket)."""
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def make_client_id_getter(trusted_proxy_hops: int):
    """Build a ``get_client_id`` callable for ``RateLimitingMiddleware``.

    Over HTTP: the peer IP. With ``trusted_proxy_hops = N > 0``, the Nth entry
    from the RIGHT of X-Forwarded-For (entries appended by our own N proxies; the
    leftmost entries are client-controlled and never used). Too few entries or an
    empty/garbage value falls back to the peer IP. Over stdio / no request: a
    fixed key.
    """

    def get_client_id(context: MiddlewareContext) -> str:
        try:
            request = get_http_request()
        except RuntimeError:
            return LOCAL_CLIENT
        client = request.client
        peer = client.host if client and client.host else LOCAL_CLIENT
        if trusted_proxy_hops > 0:
            # Join repeated X-Forwarded-For header lines (a proxy may append its
            # own line instead of extending the client's); .get() would return
            # only the first, client-controlled one.
            raw = ",".join(request.headers.getlist("x-forwarded-for"))
            entries = [e.strip() for e in raw.split(",")]
            if len(entries) >= trusted_proxy_hops:
                candidate = _normalize_ip(entries[-trusted_proxy_hops])
                if candidate:
                    return candidate
        return peer

    return get_client_id


def _stderr_logger(name: str) -> logging.Logger:
    """A logger that writes only to stderr (stdout is the stdio MCP channel)."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not any(getattr(h, "_calc_stderr", False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stderr)
        handler._calc_stderr = True  # type: ignore[attr-defined]
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    return logger


def install_middleware(mcp: FastMCP, settings: Settings) -> None:
    # Order matters: the first middleware added is the OUTERMOST.
    # 0. Usage metrics (outermost): UsageMiddleware must come first so its duration
    #    covers the whole request and its error classification matches what the
    #    client receives, including rate-limit rejections. No-op without an
    #    OpenTelemetry SDK/exporter configured.
    # 1. Logging: sees every request, including ones rejected below.
    #    Payloads are off, so tool arguments are never logged.
    # 2. Rate limiting: rejects abusive clients before any tool work happens.
    # 3. Response limiting (innermost): wraps only the tool result.
    mcp.add_middleware(UsageMiddleware(user_id="omit"))  # no auth, so no user identity
    if settings.log_json:
        mcp.add_middleware(StructuredLoggingMiddleware(
            logger=_stderr_logger("calculator_mcp.access"),
            include_payloads=False,
            include_payload_length=False,
        ))
    else:
        mcp.add_middleware(LoggingMiddleware(
            logger=_stderr_logger("calculator_mcp.access"),
            include_payloads=False,
            include_payload_length=False,
        ))
    mcp.add_middleware(RateLimitingMiddleware(
        max_requests_per_second=settings.rate_limit_rps,
        burst_capacity=settings.rate_limit_burst,
        get_client_id=make_client_id_getter(settings.trusted_proxy_hops),
    ))
    mcp.add_middleware(ResponseLimitingMiddleware(
        max_size=settings.max_response_bytes, tools=RESPONSE_LIMITED_TOOLS
    ))
