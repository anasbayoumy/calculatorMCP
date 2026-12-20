"""HTTP deployment tests: in-process ASGI (no sockets) plus config parsing."""

import pytest
from fastmcp.utilities.tests import asgi_server

from calculator_mcp import asgi
from calculator_mcp.asgi import http_app_kwargs
from calculator_mcp.config import ConfigError, Settings
from calculator_mcp.server import create_server

MCP_HEADERS = {
    "accept": "application/json, text/event-stream",
    "content-type": "application/json",
}
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "t", "version": "0"},
    },
}


def serving(settings: Settings | None = None):
    settings = settings or Settings(rate_limit_rps=100_000, rate_limit_burst=1_000_000)
    return asgi_server(create_server(settings), **http_app_kwargs(settings))


async def test_health():
    async with serving() as running:
        async with running.http_client() as http:
            r = await http.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_tool_call_over_http():
    async with serving() as running:
        async with running.client() as client:
            result = await client.call_tool("add", {"a": 2, "b": 3})
            assert result.data == 5
            result = await client.call_tool("evaluate", {"expression": "2 * (3 + 4)"})
            assert result.data == 14


async def test_stateless_across_separate_clients():
    async with serving() as running:
        async with running.client() as first:
            assert await first.call_tool("add", {"a": 1, "b": 1})
        async with running.client() as second:
            assert (await second.call_tool("multiply", {"a": 3, "b": 4})).data == 12
        async with running.http_client() as http:
            r = await http.post("/mcp", headers=MCP_HEADERS, json=INIT)
            assert r.status_code == 200
            assert "mcp-session-id" not in r.headers  # stateless: no sessions


async def test_bad_host_rejected_when_restricted():
    settings = Settings(
        rate_limit_rps=100_000, rate_limit_burst=1_000_000, allowed_hosts=("calc.example.com",)
    )
    async with serving(settings) as running:
        async with running.http_client() as http:
            bad = await http.post("/mcp", headers={**MCP_HEADERS, "host": "evil.test"}, json=INIT)
            good = await http.post(
                "/mcp", headers={**MCP_HEADERS, "host": "calc.example.com"}, json=INIT
            )
    assert bad.status_code == 421
    assert good.status_code == 200


async def test_bad_origin_rejected_when_restricted():
    settings = Settings(
        rate_limit_rps=100_000,
        rate_limit_burst=1_000_000,
        allowed_hosts=("calc.example.com",),
        allowed_origins=("https://app.example.com",),
    )
    headers = {**MCP_HEADERS, "host": "calc.example.com"}
    async with serving(settings) as running:
        async with running.http_client() as http:
            bad = await http.post(
                "/mcp", headers={**headers, "origin": "https://evil.test"}, json=INIT
            )
            good = await http.post(
                "/mcp", headers={**headers, "origin": "https://app.example.com"}, json=INIT
            )
    assert bad.status_code == 403
    assert good.status_code == 200


async def test_oversized_body_gets_413():
    settings = Settings(
        rate_limit_rps=100_000, rate_limit_burst=1_000_000, max_request_bytes=1024
    )
    big = {**INIT, "params": {**INIT["params"], "pad": "x" * 5000}}
    async with serving(settings) as running:
        async with running.http_client() as http:
            r = await http.post("/mcp", headers=MCP_HEADERS, json=big)
            ok = await http.post("/mcp", headers=MCP_HEADERS, json=INIT)
    assert r.status_code == 413
    assert ok.status_code == 200


async def test_xff_ignored_with_zero_hops_even_from_loopback():
    # All requests come from the same (loopback) peer. With hops=0 a changing
    # X-Forwarded-For must NOT split them into separate rate-limit buckets, so the
    # tiny bucket is exhausted despite the distinct XFF values.
    settings = Settings(rate_limit_rps=0.001, rate_limit_burst=2, trusted_proxy_hops=0)
    async with serving(settings) as running:
        async with running.http_client() as http:
            for i in range(8):
                await http.post(
                    "/mcp",
                    headers={**MCP_HEADERS, "x-forwarded-for": f"203.0.113.{i}"},
                    json={"jsonrpc": "2.0", "id": i, "method": "tools/list"},
                )
            limited = await http.post(
                "/mcp",
                headers={**MCP_HEADERS, "x-forwarded-for": "198.51.100.99"},
                json={"jsonrpc": "2.0", "id": 99, "method": "tools/list"},
            )
    assert "rate limit" in limited.text.lower()


async def test_xff_honored_with_one_hop():
    # Control for the test above: with hops=1 distinct XFF values are distinct buckets.
    settings = Settings(rate_limit_rps=0.001, rate_limit_burst=2, trusted_proxy_hops=1)
    async with serving(settings) as running:
        async with running.http_client() as http:
            for i in range(8):
                r = await http.post(
                    "/mcp",
                    headers={**MCP_HEADERS, "x-forwarded-for": f"203.0.113.{i}"},
                    json={"jsonrpc": "2.0", "id": i, "method": "tools/list"},
                )
                assert "rate limit" not in r.text.lower()


async def test_health_not_rate_limited():
    settings = Settings(rate_limit_rps=0.001, rate_limit_burst=1)
    async with serving(settings) as running:
        async with running.http_client() as http:
            for _ in range(20):
                assert (await http.get("/health")).status_code == 200


def test_serve_disables_uvicorn_proxy_headers(monkeypatch):
    calls = {}
    monkeypatch.setattr(asgi.uvicorn, "run", lambda app, **kw: calls.update(kw))
    asgi.serve("127.0.0.1", 1234)
    assert calls["proxy_headers"] is False
    assert (calls["host"], calls["port"]) == ("127.0.0.1", 1234)


def test_new_settings_defaults():
    s = Settings.from_env({})
    assert s.allowed_hosts == ()
    assert s.allowed_origins == ()
    assert s.max_request_bytes == 16_384


def test_new_settings_parsing():
    s = Settings.from_env(
        {
            "CALC_ALLOWED_HOSTS": " calc.example.com, *.internal ,,",
            "CALC_ALLOWED_ORIGINS": "https://a.example.com,https://b.example.com",
            "CALC_MAX_REQUEST_BYTES": "2048",
        }
    )
    assert s.allowed_hosts == ("calc.example.com", "*.internal")
    assert s.allowed_origins == ("https://a.example.com", "https://b.example.com")
    assert s.max_request_bytes == 2048


@pytest.mark.parametrize(
    "env",
    [
        {"CALC_MAX_REQUEST_BYTES": "0"},
        {"CALC_MAX_REQUEST_BYTES": "abc"},
        {"CALC_ALLOWED_HOSTS": "https://calc.example.com"},
    ],
)
def test_new_settings_invalid(env):
    with pytest.raises(ConfigError):
        Settings.from_env(env)
