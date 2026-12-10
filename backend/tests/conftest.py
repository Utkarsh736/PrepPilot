"""Shared test fixtures — keep process-local limiters/counters deterministic."""

import pytest

from app import observability
from app.security import ratelimit


@pytest.fixture(autouse=True)
def reset_process_state():
    ratelimit.limiter.reset()
    observability.reset()
    yield
    ratelimit.limiter.reset()
