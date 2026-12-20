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

### HTTP (production)

`--transport http` serves `calculator_mcp.asgi:app` (stateless Streamable HTTP at `/mcp`, `GET /health`) with uvicorn, with `proxy_headers=False` so client IPs come only from our own `CALC_TRUSTED_PROXY_HOPS` logic. You can also run `uvicorn calculator_mcp.asgi:app`, but then pass `--no-proxy-headers`.

```bash
uv run calculator-mcp --transport http --host 0.0.0.0 --port 8000
curl http://127.0.0.1:8000/health      # {"status":"ok"}
```

`/health` is a custom route: it bypasses MCP middleware (no rate limiting, logging or usage metrics) and any future auth, but it is still behind the Host/Origin guard.

### Docker

```bash
docker build -t calculator-mcp .
docker run --rm -p 8000:8000 -e CALC_ALLOWED_HOSTS=calc.example.com calculator-mcp
```

Multi-stage image, non-root user, `EXPOSE 8000`, a stdlib-based `HEALTHCHECK` on `/health`, and a default command that serves HTTP on `0.0.0.0:8000`.

### Behind a reverse proxy

- Set `CALC_ALLOWED_HOSTS` to the public hostname(s) (e.g. `calc.example.com`). The proxy must forward the `Host` header; a rejected Host gets `421`. Matching ignores the port and supports `*` wildcards. Localhost names stay allowed, so the container health check works.
- Set `CALC_TRUSTED_PROXY_HOPS` to the number of proxies you run in front (e.g. `1` for one load balancer). Leave it `0` if clients connect directly; otherwise every client behind the proxy shares one rate-limit bucket (the proxy's IP). Never set it higher than your real proxy count: `X-Forwarded-For` entries to the left are client-controlled.
- Browser origins are only needed for browser-based clients: set `CALC_ALLOWED_ORIGINS`. Requests without an `Origin` header (normal MCP clients) are unaffected.
- `CALC_ALLOWED_HOSTS` is required for any non-local deployment. Without it ("auto" mode) the app only accepts `localhost`/`127.0.0.1`/`::1` Host values and answers `421` to everything else, whatever address it is bound to (fail closed). `CALC_ALLOWED_ORIGINS` is optional.

### Observability

`UsageMiddleware` records tool-call metrics (`mcp.server.operation.duration`) and FastMCP emits traces via the OpenTelemetry API; both are no-ops until an SDK is configured. No exporter is bundled. To export, install them in your deployment image and wrap the command:

```bash
pip install opentelemetry-distro opentelemetry-exporter-otlp
OTEL_SERVICE_NAME=calculator-mcp OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4317 \
  opentelemetry-instrument calculator-mcp --transport http --host 0.0.0.0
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
| `CALC_ALLOWED_HOSTS` | *(empty)* | Comma-separated public hostnames allowed in the `Host` header (setting it enables strict Host checking) |
| `CALC_ALLOWED_ORIGINS` | *(empty)* | Comma-separated browser origins (e.g. `https://app.example.com`) allowed in `Origin` |
| `CALC_MAX_REQUEST_BYTES` | `16384` | Max HTTP request body; larger gets `413` |

Invalid values fail at startup with a clear error. Rate limits are per process/replica.

See [DESIGN.md](DESIGN.md) for the roadmap.
