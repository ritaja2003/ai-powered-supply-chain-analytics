"""Tests for src/ingestion/load_fx_rates.py with a fake HTTP session (no network, no key)."""

import json
from datetime import date
from decimal import Decimal

import pytest

from src.ingestion import load_fx_rates as fx
from src.utils.db import ConfigError


class FakeResponse:
    def __init__(self, status, body):
        self.status_code = status
        self._text = json.dumps(body) if not isinstance(body, str) else body

    def json(self, parse_float=float):
        return json.loads(self._text, parse_float=parse_float)


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(fx.time, "sleep", lambda s: None)


def ok(rate=86.12345678):
    return FakeResponse(200, {"base": "USD", "rates": {"INR": rate}})


def test_rate_is_exact_decimal_and_url_has_no_key():
    s = FakeSession(ok())
    assert fx.fetch_rate(s, date(2025, 3, 1), "USD", "INR") == Decimal("86.12345678")
    url, params = s.calls[0]
    assert url.endswith("/historical/2025-03-01.json")
    assert params == {"symbols": "INR"}  # App ID travels in the header only


def test_app_id_goes_in_header():
    assert fx.make_session("abc123").headers["Authorization"] == "Token abc123"


def test_api_error_is_reported():
    s = FakeSession(FakeResponse(401, {"error": True, "status": 401, "message": "invalid_app_id",
                                       "description": "Invalid App ID provided."}))
    with pytest.raises(fx.FxError, match="invalid_app_id"):
        fx.fetch_rate(s, date(2025, 3, 1), "USD", "INR")


def test_server_errors_are_retried():
    s = FakeSession(FakeResponse(503, "busy"), FakeResponse(429, "slow down"), ok())
    assert fx.fetch_rate(s, date(2025, 3, 1), "USD", "INR") > 0
    assert len(s.calls) == 3


def test_implausible_rate_is_rejected():
    with pytest.raises(fx.FxError, match="implausible"):
        fx.fetch_rate(FakeSession(ok(rate=0.012)), date(2025, 3, 1), "USD", "INR")


def test_missing_currency_is_rejected():
    s = FakeSession(FakeResponse(200, {"base": "USD", "rates": {"EUR": 0.9}}))
    with pytest.raises(fx.FxError, match="no USD->INR"):
        fx.fetch_rate(s, date(2025, 3, 1), "USD", "INR")


def test_config_requires_real_app_id():
    with pytest.raises(ConfigError, match="OPENEXCHANGERATES_APP_ID"):
        fx.load_fx_config({"OPENEXCHANGERATES_APP_ID": "your-app-id"})
    with pytest.raises(ConfigError, match="BASE_CURRENCY=USD"):
        fx.load_fx_config({"OPENEXCHANGERATES_APP_ID": "x", "BASE_CURRENCY": "INR"})
    assert fx.load_fx_config({"OPENEXCHANGERATES_APP_ID": "x"}) == ("x", "USD", "INR")


def test_date_range_is_inclusive():
    days = fx.date_range(date(2025, 3, 1), date(2025, 5, 17))
    assert len(days) == 78 and days[0] == date(2025, 3, 1) and days[-1] == date(2025, 5, 17)
