from __future__ import annotations

import math

import pandas as pd

from src.analytics.market_metrics import (
    calculate_market_metrics,
    classify_price_observation_profile,
)


def candles(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def test_opening_probability_uses_first_valid_observation() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:00:00Z", "yes_price": None, "price_source": "unavailable", "volume": 0},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.4, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:02:00Z", "yes_price": 0.7, "price_source": "bid_ask_midpoint", "volume": 2},
            ]
        )
    )

    assert metrics["opening_probability"] == 0.4
    assert metrics["opening_price_source"] == "trade_close"


def test_closing_probability_uses_last_valid_observation() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.4, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:02:00Z", "yes_price": None, "price_source": "unavailable", "volume": 0},
            ]
        )
    )

    assert metrics["closing_probability"] == 0.4
    assert metrics["closing_price_source"] == "trade_close"


def test_minimum_peak_change_and_range_are_correct() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.4, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:02:00Z", "yes_price": 0.2, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:03:00Z", "yes_price": 0.7, "price_source": "trade_close", "volume": 1},
            ]
        )
    )

    assert metrics["minimum_probability"] == 0.2
    assert metrics["peak_probability"] == 0.7
    assert math.isclose(metrics["probability_point_change"], 0.3)
    assert metrics["absolute_probability_point_change"] == abs(metrics["probability_point_change"])
    assert math.isclose(metrics["probability_range"], 0.5)


def test_largest_positive_and_negative_consecutive_moves_are_correct() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.2, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:05:00Z", "yes_price": 0.7, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:06:00Z", "yes_price": 0.3, "price_source": "trade_close", "volume": 1},
            ]
        )
    )

    assert math.isclose(metrics["largest_positive_move"], 0.5)
    assert str(metrics["largest_positive_move_timestamp"]) == "2026-01-01 00:05:00+00:00"
    assert math.isclose(metrics["largest_negative_move"], -0.4)
    assert str(metrics["largest_negative_move_timestamp"]) == "2026-01-01 00:06:00+00:00"


def test_null_yes_price_rows_are_ignored_for_movement() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.2, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:02:00Z", "yes_price": None, "price_source": "unavailable", "volume": 9},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:05:00Z", "yes_price": 0.7, "price_source": "bid_ask_midpoint", "volume": 1},
            ]
        )
    )

    assert math.isclose(metrics["largest_positive_move"], 0.5)
    assert metrics["total_candle_volume"] == 11


def test_single_observation_market_works() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.42, "price_source": "trade_close", "volume": 1},
            ]
        )
    )

    assert metrics["opening_probability"] == 0.42
    assert metrics["closing_probability"] == 0.42
    assert metrics["probability_point_change"] == 0
    assert metrics["largest_positive_move"] is None
    assert metrics["largest_negative_move"] is None


def test_all_null_market_is_handled_cleanly() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": None, "price_source": "unavailable", "volume": 1},
            ]
        )
    )

    assert metrics["opening_probability"] is None
    assert metrics["closing_probability"] is None
    assert metrics["probability_point_change"] is None


def test_price_source_counts_and_trade_ratio_are_correct() -> None:
    metrics = calculate_market_metrics(
        candles(
            [
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:01:00Z", "yes_price": 0.1, "price_source": "trade_close", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:02:00Z", "yes_price": 0.2, "price_source": "bid_ask_midpoint", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:03:00Z", "yes_price": 0.3, "price_source": "previous_trade", "volume": 1},
                {"market_ticker": "M1", "timestamp": "2026-01-01T00:04:00Z", "yes_price": None, "price_source": "unavailable", "volume": 1},
            ]
        )
    )

    assert metrics["trade_candle_count"] == 1
    assert metrics["quote_candle_count"] == 1
    assert metrics["previous_trade_candle_count"] == 1
    assert metrics["unavailable_price_count"] == 1
    assert metrics["trade_observation_ratio"] == 0.25


def test_price_observation_profile_thresholds_work() -> None:
    assert classify_price_observation_profile(0.50) == "trade_rich"
    assert classify_price_observation_profile(0.20) == "mixed"
    assert classify_price_observation_profile(0.19) == "quote_dominant"
    assert classify_price_observation_profile(0.0) == "no_trade_observations"
