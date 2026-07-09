from __future__ import annotations

import pandas as pd

from src.analytics.replay import (
    get_event_market_state_at_timestamp,
    get_event_replay_window,
)


def markets_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"event_ticker": "E1", "market_ticker": "M1", "mention_label": "One"},
            {"event_ticker": "E1", "market_ticker": "M2", "mention_label": "Two"},
            {"event_ticker": "E2", "market_ticker": "M3", "mention_label": "Three"},
        ]
    )


def candles_df() -> pd.DataFrame:
    df = pd.DataFrame(
        [
            {
                "market_ticker": "M1",
                "timestamp": "2026-01-01T00:01:00Z",
                "yes_price": 0.10,
                "price_source": "trade_close",
                "yes_bid_close": 0.09,
                "yes_ask_close": 0.11,
                "volume": 1,
                "open_interest": 10,
            },
            {
                "market_ticker": "M1",
                "timestamp": "2026-01-01T00:03:00Z",
                "yes_price": 0.90,
                "price_source": "trade_close",
                "yes_bid_close": 0.89,
                "yes_ask_close": 0.91,
                "volume": 2,
                "open_interest": 11,
            },
            {
                "market_ticker": "M2",
                "timestamp": "2026-01-01T00:02:00Z",
                "yes_price": 0.40,
                "price_source": "bid_ask_midpoint",
                "yes_bid_close": 0.30,
                "yes_ask_close": 0.50,
                "volume": 0,
                "open_interest": 12,
            },
        ]
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def test_replay_never_uses_future_candle() -> None:
    state = get_event_market_state_at_timestamp(
        markets_df(), candles_df(), "E1", "2026-01-01T00:02:30Z"
    )

    row = state[state["market_ticker"] == "M1"].iloc[0]
    assert row["yes_price"] == 0.10
    assert str(row["timestamp"]) == "2026-01-01 00:01:00+00:00"


def test_replay_returns_latest_candle_at_or_before_selected_timestamp() -> None:
    state = get_event_market_state_at_timestamp(
        markets_df(), candles_df(), "E1", "2026-01-01T00:03:00Z"
    )

    row = state[state["market_ticker"] == "M1"].iloc[0]
    assert row["yes_price"] == 0.90


def test_replay_window_returns_correct_first_and_last_timestamps() -> None:
    window = get_event_replay_window(markets_df(), candles_df(), "E1")

    assert str(window["first_timestamp"]) == "2026-01-01 00:01:00+00:00"
    assert str(window["last_timestamp"]) == "2026-01-01 00:03:00+00:00"
