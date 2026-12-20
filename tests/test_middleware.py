import json
import logging
from types import SimpleNamespace

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from calculator_mcp import middleware as mw
from calculator_mcp.config import Settings
from calculator_mcp.server import create_server


async def test_rate_limit_rejects_quick_calls():
    # Limits count every MCP request (discover, tools/list, tools/call), and the
    # client issues extra ones, so assert on behaviour rather than exact counts:
    # a rejection occurs within a few quick calls.
    server = create_server(Settings(rate_limit_rps=0.001, rate_limit_burst=2))
    async with Client(server) as client:
        ok = 0
        with pytest.raises(Exception, match="(?i)rate limit"):
            for _ in range(6):
                await client.call_tool("add", {"a": 1, "b": 2})
                ok += 1
        assert ok < 6


def _patch_request(monkeypatch, request):
    def fake():
        if request is None:
            raise RuntimeError("No active HTTP request found.")
        return request

    monkeypatch.setattr(mw, "get_http_request", fake)


def _req(host, xff=None):
    from starlette.datastructures import Headers

    raw = [(b"x-forwarded-for", x.encode()) for x in ([xff] if isinstance(xff, str) else xff or [])]
    headers = Headers(raw=raw)
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


def test_client_id_stdio_fallback(monkeypatch):
    _patch_request(monkeypatch, None)
    assert mw.make_client_id_getter(1)(None) == "local"


def test_client_id_direct_ip(monkeypatch):
    _patch_request(monkeypatch, _req("1.2.3.4"))
    assert mw.make_client_id_getter(0)(None) == "1.2.3.4"


def test_xff_ignored_when_hops_zero(monkeypatch):
    _patch_request(monkeypatch, _req("1.2.3.4", "9.9.9.9, 8.8.8.8"))
    assert mw.make_client_id_getter(0)(None) == "1.2.3.4"


def test_one_hop_uses_rightmost_and_ignores_spoofed_left(monkeypatch):
    # nginx appends the real client IP; the attacker controls everything left of it.
    for spoof in ("6.6.6.6", "7.7.7.7, 5.5.5.5", "garbage"):
        _patch_request(monkeypatch, _req("10.0.0.1", f"{spoof}, 9.9.9.9"))
        assert mw.make_client_id_getter(1)(None) == "9.9.9.9"


def test_two_hops(monkeypatch):
    _patch_request(monkeypatch, _req("10.0.0.1", "6.6.6.6, 9.9.9.9, 10.0.0.2"))
    assert mw.make_client_id_getter(2)(None) == "9.9.9.9"
    _patch_request(monkeypatch, _req("10.0.0.1", "6.6.6.6, 7.7.7.7, 9.9.9.9, 10.0.0.2"))
    assert mw.make_client_id_getter(2)(None) == "9.9.9.9"


def test_whitespace_stripped(monkeypatch):
    _patch_request(monkeypatch, _req("10.0.0.1", "  6.6.6.6 ,   9.9.9.9  "))
    assert mw.make_client_id_getter(1)(None) == "9.9.9.9"


@pytest.mark.parametrize("xff", ["", "   ", "1.1.1.1,", "not-an-ip", ",,,", "1.1.1.1"])
def test_fallback_to_peer(monkeypatch, xff):
    hops = 2 if xff == "1.1.1.1" else 1
    _patch_request(monkeypatch, _req("10.0.0.1", xff or None))
    assert mw.make_client_id_getter(hops)(None) == "10.0.0.1"


async def test_output_schemas_preserved():
    server = create_server(Settings())
    async with Client(server) as client:
        tools = await client.list_tools()
    assert tools
    assert all(t.output_schema for t in tools)


async def test_response_truncated(monkeypatch):
    monkeypatch.setattr(mw, "RESPONSE_LIMITED_TOOLS", ["big"])
    server = create_server(Settings(max_response_bytes=300))

    @server.tool
    def big() -> str:
        return "x" * 5000

    async with Client(server) as client:
        res = await client.call_tool("big", {})
    text = res.content[0].text
    assert "truncated" in text
    assert len(text) < 300


async def test_logging_no_args_no_stdout(capsys):
    records = []

    class H(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    logger = logging.getLogger("calculator_mcp.access")
    h = H()
    logger.addHandler(h)
    try:
        server = create_server(Settings(log_json=True))
        async with Client(server) as client:
            await client.call_tool("add", {"a": 123456, "b": 654321})
        server2 = create_server(Settings(log_json=False))
        async with Client(server2) as client:
            await client.call_tool("add", {"a": 123456, "b": 654321})
    finally:
        logger.removeHandler(h)
    assert records
    assert not any("123456" in r or "654321" in r for r in records)
    assert any("tools/call" in r for r in records)
    json.loads(next(r for r in records if r.startswith("{")))
    out, err = capsys.readouterr()
    assert out == ""


def test_logger_handler_targets_stderr():
    import sys

    logger = mw._stderr_logger("calculator_mcp.access")
    handlers = [h for h in logger.handlers if getattr(h, "_calc_stderr", False)]
    assert handlers and handlers[0].stream is sys.stderr
    assert logger.propagate is False


def test_multiple_xff_header_lines_are_joined(monkeypatch):
    _patch_request(monkeypatch, _req("10.0.0.1", ["6.6.6.6", "9.9.9.9"]))
    assert mw.make_client_id_getter(1)(None) == "9.9.9.9"


def test_ipv6_spellings_share_a_bucket(monkeypatch):
    _patch_request(monkeypatch, _req("10.0.0.1", "2001:0db8:0:0:0:0:0:1"))
    assert mw.make_client_id_getter(1)(None) == "2001:db8::1"
