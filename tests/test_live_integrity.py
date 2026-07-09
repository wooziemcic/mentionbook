from __future__ import annotations

import pandas as pd

from src.live.integrity import compare_live_to_local, validate_live_market_record


def test_integrity_warning_behavior() -> None:
    warnings = validate_live_market_record(
        {
            "market_ticker": "LIVE1",
            "event_ticker": "E1",
            "yes_bid": 0.7,
            "yes_ask": 0.6,
            "current_yes_probability": 1.2,
            "fetched_at": pd.Timestamp("2026-07-09T19:59:00Z"),
        },
        local_record={"market_ticker": "LOCAL1", "event_ticker": "E2"},
        request_started_at=pd.Timestamp("2026-07-09T20:00:00Z"),
    )

    assert "market ticker mismatch" in warnings
    assert "event ticker mismatch" in warnings
    assert "yes_bid greater than yes_ask" in warnings
    assert "current_yes_probability outside 0.0-1.0 range" in warnings
    assert "fetched_at is before request start time" in warnings


def test_integrity_accepts_valid_record() -> None:
    warnings = validate_live_market_record(
        {
            "market_ticker": "M1",
            "event_ticker": "E1",
            "yes_bid": 0.4,
            "yes_ask": 0.5,
            "current_yes_probability": 0.45,
            "fetched_at": pd.Timestamp("2026-07-09T20:00:01Z"),
            "updated_time": pd.Timestamp("2026-07-09T19:59:00Z"),
        },
        local_record={"market_ticker": "M1", "event_ticker": "E1"},
        request_started_at=pd.Timestamp("2026-07-09T20:00:00Z"),
    )

    assert warnings == []


def test_live_local_comparison() -> None:
    local = pd.DataFrame(
        [
            {
                "market_ticker": "M1",
                "event_ticker": "E1",
                "mention_label": "One",
                "closing_probability": 0.40,
                "last_timestamp": pd.Timestamp("2026-07-09T19:00:00Z"),
            },
            {
                "market_ticker": "M2",
                "event_ticker": "E1",
                "mention_label": "Two",
                "closing_probability": 0.80,
                "last_timestamp": pd.Timestamp("2026-07-09T19:00:00Z"),
            },
        ]
    )
    live = pd.DataFrame(
        [
            {
                "market_ticker": "M1",
                "current_yes_probability": 0.45,
                "current_probability_source": "last_price",
                "fetched_at": pd.Timestamp("2026-07-09T20:00:00Z"),
            },
            {
                "market_ticker": "M3",
                "current_yes_probability": 0.20,
                "current_probability_source": "bid_ask_midpoint",
                "fetched_at": pd.Timestamp("2026-07-09T20:00:00Z"),
            },
        ]
    )

    comparison, summary = compare_live_to_local(local, live)

    row = comparison[comparison["market_ticker"] == "M1"].iloc[0]
    assert row["difference"] == 0.04999999999999999
    assert summary["markets_compared"] == 1
    assert summary["markets_missing_live"] == 1
    assert summary["markets_missing_local"] == 1
    assert summary["largest_positive_difference"] == 0.04999999999999999
