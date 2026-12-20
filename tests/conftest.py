import os

# The module-level server shares one "local" rate-limit bucket across all tests;
# raise the limit before it is imported. Rate limiting itself is tested in
# test_middleware.py with dedicated servers.
os.environ.setdefault("CALC_RATE_LIMIT_RPS", "100000")
os.environ.setdefault("CALC_RATE_LIMIT_BURST", "1000000")
