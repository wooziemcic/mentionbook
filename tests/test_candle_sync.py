from __future__ import annotations

import pandas as pd
import pytest

from src.api.kalshi_client import KalshiClientError
from src.processing.normalize_candles import normalize_candles
from src.sync.candle_sync import (
    build_candle_request,
    fetch_candles_for_requests,
    market_uses_historical_endpoint,
)
from src.sync.time_utils import to_unix_seconds


def _market(**updates) -> dict:
    row = {
        "market_ticker": "M1",
        "event_ticker": "EV",
        "open_time": pd.Timestamp("2026-07-09T12:00:00Z"),
        "created_time": pd.Timestamp("2026-07-09T11:00:00Z"),
        "updated_time": pd.Timestamp("2026-07-09T13:00:00Z"),
        "close_time": pd.Timestamp("2026-07-09T14:00:00Z"),
        "expiration_time": pd.Timestamp("2026-07-09T14:00:00Z"),
        "status": "active",
    }
    row.update(updates)
    return row


def test_existing_market_candle_start_boundary_uses_last_local_with_overlap() -> None:
    request = build_candle_request(
        _market(),
        {"last_local_candle_ts": pd.Timestamp("2026-07-09T13:30:00Z")},
        cutoff_payload=None,
        now=pd.Timestamp("2026-07-09T13:45:00Z"),
    )
    assert request is not None
    assert request.start_ts == to_unix_seconds(pd.Timestamp("2026-07-09T13:29:00Z"))


def test_new_market_candle_start_boundary_uses_open_time() -> None:
    request = build_candle_request(
        _market(),
        None,
        cutoff_payload=None,
        now=pd.Timestamp("2026-07-09T13:45:00Z"),
    )
    assert request is not None
    assert request.start_ts == to_unix_seconds(pd.Timestamp("2026-07-09T12:00:00Z"))


def test_unix_seconds_conversion_is_seconds_not_millis() -> None:
    assert to_unix_seconds(pd.Timestamp("1970-01-01T00:01:00Z")) == 60


def test_historical_endpoint_routing_uses_cutoff_for_finalish_markets() -> None:
    market = _market(status="settled", expiration_time=pd.Timestamp("2026-01-01T00:00:00Z"))
    cutoff = {"market_settled_ts": "2026-02-01T00:00:00Z"}
    assert market_uses_historical_endpoint(market, cutoff)


def test_current_endpoint_routing_for_non_archived_market() -> None:
    market = _market(status="active", expiration_time=pd.Timestamp("2026-07-09T14:00:00Z"))
    cutoff = {"market_settled_ts": "2026-02-01T00:00:00Z"}
    assert not market_uses_historical_endpoint(market, cutoff)


class _FakeClient:
    def __init__(self) -> None:
        self.current_calls = 0
        self.historical_calls = 0

    def get_market_candlesticks(self, *_args, **_kwargs):
        self.current_calls += 1
        return {"candlesticks": [{"end_period_ts": 60, "price": {"close_dollars": "0.4200"}}]}

    def get_historical_market_candlesticks(self, *_args, **_kwargs):
        self.historical_calls += 1
        return {"candlesticks": [{"end_period_ts": 60, "price": {"close_dollars": "0.4300"}}]}


def test_normal_candle_endpoint_routing_fetches_current() -> None:
    request = build_candle_request(
        _market(),
        None,
        cutoff_payload=None,
        now=pd.Timestamp("2026-07-09T12:01:00Z"),
    )
    client = _FakeClient()
    result = fetch_candles_for_requests(client, [request], request_delay_seconds=0)
    assert client.current_calls == 1
    assert client.historical_calls == 0
    assert result.markets_with_candles == 1


def test_historical_candle_endpoint_routing_fetches_historical() -> None:
    request = build_candle_request(
        _market(
            status="settled",
            open_time=pd.Timestamp("2025-12-31T23:00:00Z"),
            close_time=pd.Timestamp("2026-01-01T00:01:00Z"),
            expiration_time=pd.Timestamp("2026-01-01T00:01:00Z"),
        ),
        None,
        cutoff_payload={"market_settled_ts": "2026-02-01T00:00:00Z"},
        now=pd.Timestamp("2026-01-01T00:01:00Z"),
    )
    client = _FakeClient()
    result = fetch_candles_for_requests(client, [request], request_delay_seconds=0)
    assert client.current_calls == 0
    assert client.historical_calls == 1
    assert result.markets_with_candles == 1


def test_incremental_candles_use_existing_yes_price_logic() -> None:
    df = normalize_candles(
        {
            "market_candles": [
                {
                    "market_ticker": "M1",
                    "candlesticks": [
                        {
                            "end_period_ts": 60,
                            "price": {},
                            "yes_bid": {"close_dollars": "0.2000"},
                            "yes_ask": {"close_dollars": "0.4000"},
                        }
                    ],
                }
            ]
        }
    )
    assert df.iloc[0]["yes_price"] == pytest.approx(0.3)
    assert df.iloc[0]["price_source"] == "bid_ask_midpoint"


class _FallbackClient(_FakeClient):
    def get_market_candlesticks(self, *_args, **_kwargs):
        self.current_calls += 1
        raise KalshiClientError("not found; use historical", status_code=404)


def test_current_archived_not_found_error_falls_back_to_historical() -> None:
    request = build_candle_request(
        _market(),
        None,
        cutoff_payload=None,
        now=pd.Timestamp("2026-07-09T12:01:00Z"),
    )
    client = _FallbackClient()
    result = fetch_candles_for_requests(client, [request], request_delay_seconds=0)
    assert client.current_calls == 1
    assert client.historical_calls == 1
    assert result.failures == {}
