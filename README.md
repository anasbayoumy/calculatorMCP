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

See [DESIGN.md](DESIGN.md) for the roadmap.
