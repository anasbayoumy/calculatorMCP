"""Runtime settings read from environment variables. No secrets live here."""

import os
from collections.abc import Mapping
from dataclasses import dataclass

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


class ConfigError(ValueError):
    """Raised when an environment variable has an invalid value."""


def _bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    v = raw.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise ConfigError(f"{name} must be a boolean (true/false), got {raw!r}.")


def _number(env: Mapping[str, str], name: str, default: float, *, integer: bool) -> float:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw) if integer else float(raw)
    except ValueError:
        kind = "an integer" if integer else "a number"
        raise ConfigError(f"{name} must be {kind}, got {raw!r}.") from None
    if value != value or value in (float("inf"), float("-inf")) or value <= 0:
        raise ConfigError(f"{name} must be a positive finite value, got {raw!r}.")
    return value


def _hops(env: Mapping[str, str]) -> int:
    name = "CALC_TRUSTED_PROXY_HOPS"
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return 0
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a non-negative integer, got {raw!r}.") from None
    if value < 0:
        raise ConfigError(f"{name} must be a non-negative integer, got {raw!r}.")
    return value


@dataclass(frozen=True)
class Settings:
    rate_limit_rps: float = 5.0
    rate_limit_burst: int = 10
    trusted_proxy_hops: int = 0
    max_response_bytes: int = 10_000
    log_json: bool = True

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env
        return cls(
            rate_limit_rps=float(_number(env, "CALC_RATE_LIMIT_RPS", 5.0, integer=False)),
            rate_limit_burst=int(_number(env, "CALC_RATE_LIMIT_BURST", 10, integer=True)),
            trusted_proxy_hops=_hops(env),
            max_response_bytes=int(_number(env, "CALC_MAX_RESPONSE_BYTES", 10_000, integer=True)),
            log_json=_bool(env, "CALC_LOG_JSON", True),
        )
