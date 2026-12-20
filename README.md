# calculator-mcp

Public calculator MCP server built with [FastMCP](https://gofastmcp.com). Exposes read-only arithmetic tools with input limits and masked error details.

## Install

```bash
uv sync
```

## Run

```bash
uv run calculator-mcp                 # stdio (default)
uv run calculator-mcp --transport http --port 8000
```

## Test

```bash
uv run pytest
```

## Tools

`add`, `subtract`, `multiply`, `divide`, `modulo`, `power`, `sqrt`, and `evaluate` (safe AST-based expression evaluator: numbers, `+ - * / // % **`, parentheses; no `eval`).

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `CALC_RATE_LIMIT_RPS` | `5` | Sustained requests/second per client |
| `CALC_RATE_LIMIT_BURST` | `10` | Burst capacity per client |
| `CALC_TRUSTED_PROXY_HOPS` | `0` | Number of trusted proxies in front of the server. `0` ignores `X-Forwarded-For` and uses the peer IP; `N` uses the Nth entry from the right |
| `CALC_MAX_RESPONSE_BYTES` | `10000` | Tool responses larger than this are truncated |
| `CALC_LOG_JSON` | `true` | JSON logs (else plain text); logs go to stderr, tool arguments are never logged |

Invalid values fail at startup with a clear error. Rate limits are per process/replica.

See [DESIGN.md](DESIGN.md) for the roadmap.
