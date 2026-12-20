import pytest

from calculator_mcp.config import ConfigError, Settings


def test_defaults():
    s = Settings.from_env({})
    assert (s.rate_limit_rps, s.rate_limit_burst) == (5.0, 10)
    assert s.trusted_proxy_hops == 0
    assert s.max_response_bytes == 10_000
    assert s.log_json is True


def test_overrides():
    s = Settings.from_env({
        "CALC_RATE_LIMIT_RPS": "2.5",
        "CALC_RATE_LIMIT_BURST": "7",
        "CALC_TRUSTED_PROXY_HOPS": "2",
        "CALC_MAX_RESPONSE_BYTES": "500",
        "CALC_LOG_JSON": "off",
    })
    assert s == Settings(2.5, 7, 2, 500, False)


@pytest.mark.parametrize("name,val", [
    ("CALC_RATE_LIMIT_RPS", "abc"),
    ("CALC_RATE_LIMIT_RPS", "0"),
    ("CALC_RATE_LIMIT_RPS", "-1"),
    ("CALC_RATE_LIMIT_RPS", "nan"),
    ("CALC_RATE_LIMIT_RPS", "inf"),
    ("CALC_RATE_LIMIT_BURST", "1.5"),
    ("CALC_RATE_LIMIT_BURST", "0"),
    ("CALC_MAX_RESPONSE_BYTES", "-5"),
    ("CALC_TRUSTED_PROXY_HOPS", "maybe"),
    ("CALC_TRUSTED_PROXY_HOPS", "-1"),
    ("CALC_TRUSTED_PROXY_HOPS", "1.5"),
    ("CALC_LOG_JSON", "2"),
])
def test_invalid(name, val):
    with pytest.raises(ConfigError, match=name):
        Settings.from_env({name: val})


def test_frozen():
    with pytest.raises(Exception):
        Settings().log_json = False  # type: ignore[misc]


def test_no_syntax_warning():
    import warnings

    from fastmcp.exceptions import ToolError

    from calculator_mcp.evaluator import evaluate_expression

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            evaluate_expression("1if 1else 2")
        except ToolError:
            pass
