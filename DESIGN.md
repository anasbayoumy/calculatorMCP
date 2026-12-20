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
3. Middleware hardening
4. HTTP / Docker / health / CI
