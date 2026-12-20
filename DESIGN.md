# Design

## Stack
Python 3.11+, `fastmcp>=4.2,<4.3`, uv, pytest (+ pytest-asyncio).

## Tools
`add`, `subtract`, `multiply`, `divide`, `modulo`, `power`, `sqrt`, `evaluate(expression)` via a safe AST parser (phase 2, done). All annotated read-only / idempotent / non-destructive / closed-world.

## Safety
- `mask_error_details=True`; user-facing failures raised as `ToolError` with safe, actionable messages.
- Input limits: expression length, allowed operators, exponent size, digit count, `|input| <= 1e15`, finite results.
- `timeout=2.0` on `evaluate`.
- `RateLimitingMiddleware` with `get_client_id` derived from client IP (default is one global bucket; limits are per replica).
- `ResponseLimitingMiddleware`.
- Middleware order (first = outermost): logging, rate limiting, response limiting. Logging payloads are off (no tool arguments in logs); logs go to stderr.
- Rate limits are per process/replica, not shared across replicas.
- Client IP: peer IP by default. `CALC_TRUSTED_PROXY_HOPS=N` takes the Nth `X-Forwarded-For` entry from the RIGHT (the leftmost entries are client-controlled and spoofable); too few or invalid entries fall back to the peer IP.
- `ResponseLimitingMiddleware` is wired but limited to no tools (`RESPONSE_LIMITED_TOOLS = []`): it strips `output_schema` from every tool it covers, and every result is one float with `evaluate` input capped at 200 chars, so responses are inherently tiny.
- `ErrorHandlingMiddleware` deliberately not used: it rewrites `ToolError` into `MCPError("Internal error: ...")`, changing client-visible results.
- Host/Origin protection.
- No auth at launch.

## Production
- Stateless HTTP (`stateless_http=True`) ASGI app under Uvicorn.
- `/health` via `@mcp.custom_route`.
- `StructuredLoggingMiddleware`, `UsageMiddleware` + OpenTelemetry.
- Docker image, `fastmcp.json`.

## Phases
1. Core + arithmetic + tests
2. Evaluator + sqrt (done)
3. Middleware hardening (done)
4. HTTP / Docker / health / CI
