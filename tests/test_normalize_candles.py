from __future__ import annotations

import pandas as pd
import pytest

from src.processing.normalize_candles import CandleNormalizationError, normalize_candles


def candle_set(candlesticks):
    return [{"market_ticker": "M1", "candlesticks": candlesticks}]


def test_trade_close_is_preferred_for_yes_price() -> None:
    df = normalize_candles(
        candle_set(
            [
                {
                    "end_period_ts": 1783375860,
                    "price": {
                        "close_dollars": "0.8500",
                        "previous_dollars": "0.7500",
                    },
                    "yes_bid": {"close_dollars": "0.0100"},
                    "yes_ask": {"close_dollars": "0.9900"},
                }
            ]
        )
    )

    assert df.iloc[0]["yes_price"] == 0.85
    assert df.iloc[0]["price_source"] == "trade_close"


def test_bid_ask_midpoint_is_used_when_trade_close_absent() -> None:
    df = normalize_candles(
        candle_set(
            [
                {
                    "end_period_ts": 1783375860,
                    "price": {},
                    "yes_bid": {"close_dollars": "0.0300"},
                    "yes_ask": {"close_dollars": "0.0500"},
                }
            ]
        )
    )

    assert df.iloc[0]["yes_price"] == 0.04
    assert df.iloc[0]["price_source"] == "bid_ask_midpoint"


def test_previous_trade_is_used_when_close_and_midpoint_unavailable() -> None:
    df = normalize_candles(
        candle_set(
            [
                {
                    "end_period_ts": 1783375860,
                    "price": {"previous_dollars": "0.4200"},
                    "yes_bid": {},
                    "yes_ask": {},
                }
            ]
        )
    )

    assert df.iloc[0]["yes_price"] == 0.42
    assert df.iloc[0]["price_source"] == "previous_trade"


def test_unavailable_price_is_handled_cleanly() -> None:
    df = normalize_candles(
        candle_set(
            [
                {
                    "end_period_ts": 1783375860,
                    "price": {},
                    "yes_bid": {},
                    "yes_ask": {},
                }
            ]
        )
    )

    assert pd.isna(df.iloc[0]["yes_price"])
    assert df.iloc[0]["price_source"] == "unavailable"


def test_unix_candle_timestamp_converts_to_utc() -> None:
    df = normalize_candles(
        candle_set(
            [
                {
                    "end_period_ts": 1783375860,
                    "price": {"close_dollars": "0.0100"},
                }
            ]
        )
    )

    assert str(df.iloc[0]["timestamp"]) == "2026-07-06 22:11:00+00:00"
    assert df["timestamp"].dt.tz is not None


def test_exact_duplicate_candles_are_deduplicated() -> None:
    candle = {
        "end_period_ts": 1783375860,
        "price": {"close_dollars": "0.0100"},
        "volume_fp": "1.00",
    }
    df = normalize_candles(candle_set([candle, dict(candle)]))

    assert len(df) == 1


def test_conflicting_duplicate_timestamps_raise_error() -> None:
    with pytest.raises(CandleNormalizationError, match="Conflicting duplicate"):
        normalize_candles(
            candle_set(
                [
                    {
                        "end_period_ts": 1783375860,
                        "price": {"close_dollars": "0.0100"},
                    },
                    {
                        "end_period_ts": 1783375860,
                        "price": {"close_dollars": "0.0200"},
                    },
                ]
            )
        )
