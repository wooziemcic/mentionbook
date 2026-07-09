from __future__ import annotations

import json

import httpx
import pandas as pd

from src.api.kalshi_client import KalshiClient
from src.live.market_state import (
    classify_snapshot_freshness,
    event_supports_live_state,
    get_live_market_state,
    normalize_live_market,
)


def test_live_market_normalization_and_last_price_preferred() -> None:
    fetched_at = pd.Timestamp("2026-07-09T20:00:00Z")
    record = normalize_live_market(
        {
            "ticker": "M1",
            "event_ticker": "E1",
            "yes_sub_title": "Messi",
            "status": "active",
            "last_price_dollars": "0.8500",
            "yes_bid_dollars": "0.8200",
            "yes_ask_dollars": "0.8600",
            "volume_fp": "123.45",
            "updated_time": "2026-07-09T19:59:00Z",
        },
        fetched_at=fetched_at,
    )

    assert record["market_ticker"] == "M1"
    assert record["mention_label"] == "Messi"
    assert record["current_yes_probability"] == 0.85
    assert record["current_probability_source"] == "last_price"
    assert record["volume"] == 123.45
    assert record["fetched_at"] == fetched_at
    assert record["source"] == "kalshi_live_api"


def test_bid_ask_midpoint_fallback_for_current_probability() -> None:
    record = normalize_live_market(
        {
            "ticker": "M1",
            "event_ticker": "E1",
            "custom_strike": {"Word": "Goal"},
            "yes_bid_dollars": "0.2000",
            "yes_ask_dollars": "0.3000",
        },
        fetched_at=pd.Timestamp("2026-07-09T20:00:00Z"),
    )

    assert record["mention_label"] == "Goal"
    assert record["current_yes_probability"] == 0.25
    assert record["current_probability_source"] == "bid_ask_midpoint"


def test_missing_current_probability() -> None:
    record = normalize_live_market(
        {"ticker": "M1", "event_ticker": "E1"},
        fetched_at=pd.Timestamp("2026-07-09T20:00:00Z"),
    )

    assert record["current_yes_probability"] is None
    assert record["current_probability_source"] is None


def test_get_live_market_state_uses_mocked_client() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/markets/M1")
        return httpx.Response(
            200,
            content=json.dumps(
                {
                    "market": {
                        "ticker": "M1",
                        "event_ticker": "E1",
                        "yes_sub_title": "Messi",
                        "last_price_dollars": "0.6400",
                    }
                }
            ).encode(),
        )

    client = KalshiClient(
        base_url="https://example.test/trade-api/v2",
        transport=httpx.MockTransport(handler),
    )
    with client:
        record = get_live_market_state(
            client, "M1", fetched_at=pd.Timestamp("2026-07-09T20:00:00Z")
        )

    assert record["market_ticker"] == "M1"
    assert record["current_yes_probability"] == 0.64


def test_freshness_classification() -> None:
    fetched_at = pd.Timestamp("2026-07-09T20:00:00Z")

    assert classify_snapshot_freshness(
        fetched_at, now=pd.Timestamp("2026-07-09T20:00:30Z")
    )["freshness"] == "fresh"
    assert classify_snapshot_freshness(
        fetched_at, now=pd.Timestamp("2026-07-09T20:02:00Z")
    )["freshness"] == "aging"
    assert classify_snapshot_freshness(
        fetched_at, now=pd.Timestamp("2026-07-09T20:08:00Z")
    )["freshness"] == "stale"


def test_event_live_eligibility_rule() -> None:
    assert event_supports_live_state(pd.DataFrame({"status": ["finalized"]})) is False
    assert event_supports_live_state(pd.DataFrame({"status": ["finalized", "active"]})) is True
