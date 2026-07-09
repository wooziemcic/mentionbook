from __future__ import annotations

import pandas as pd


REPLAY_COLUMNS = [
    "market_ticker",
    "mention_label",
    "timestamp",
    "yes_price",
    "price_source",
    "yes_bid_close",
    "yes_ask_close",
    "volume",
    "open_interest",
]


def _event_market_tickers(markets_df: pd.DataFrame, event_ticker: str) -> pd.DataFrame:
    return markets_df[markets_df["event_ticker"] == event_ticker][
        ["market_ticker", "mention_label"]
    ].copy()


def get_event_market_state_at_timestamp(
    markets_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    event_ticker: str,
    timestamp,
) -> pd.DataFrame:
    """Return latest known market state at or before timestamp.

    Markets with no candle at or before the selected timestamp are absent from
    the returned state. Future candles are never used or backfilled.
    """
    selected_time = pd.Timestamp(timestamp)
    if selected_time.tzinfo is None:
        selected_time = selected_time.tz_localize("UTC")
    else:
        selected_time = selected_time.tz_convert("UTC")

    event_markets = _event_market_tickers(markets_df, event_ticker)
    if event_markets.empty:
        return pd.DataFrame(columns=REPLAY_COLUMNS)

    event_tickers = set(event_markets["market_ticker"])
    eligible = candles_df[
        candles_df["market_ticker"].isin(event_tickers)
        & (candles_df["timestamp"] <= selected_time)
    ].copy()
    if eligible.empty:
        return pd.DataFrame(columns=REPLAY_COLUMNS)

    eligible = eligible.sort_values(["market_ticker", "timestamp"])
    latest = eligible.groupby("market_ticker", as_index=False).tail(1)
    state = latest.merge(event_markets, on="market_ticker", how="left")
    state = state[REPLAY_COLUMNS]
    return state.sort_values(
        ["yes_price", "mention_label", "market_ticker"],
        ascending=[False, True, True],
        na_position="last",
        kind="mergesort",
    ).reset_index(drop=True)


def get_event_replay_window(
    markets_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    event_ticker: str,
) -> dict[str, pd.Timestamp | None]:
    event_markets = _event_market_tickers(markets_df, event_ticker)
    if event_markets.empty:
        return {"first_timestamp": None, "last_timestamp": None}

    event_tickers = set(event_markets["market_ticker"])
    event_candles = candles_df[candles_df["market_ticker"].isin(event_tickers)]
    if event_candles.empty:
        return {"first_timestamp": None, "last_timestamp": None}

    return {
        "first_timestamp": event_candles["timestamp"].min(),
        "last_timestamp": event_candles["timestamp"].max(),
    }
