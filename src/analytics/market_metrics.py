from __future__ import annotations

from typing import Any

import pandas as pd


PRICE_SOURCE_TRADE = "trade_close"
PRICE_SOURCE_QUOTE = "bid_ask_midpoint"
PRICE_SOURCE_PREVIOUS = "previous_trade"
PRICE_SOURCE_UNAVAILABLE = "unavailable"

PRICE_OBSERVATION_PROFILES = {
    "trade_rich": "trade_close observations are at least 50% of all candles",
    "mixed": "trade_close observations are at least 20% and less than 50% of all candles",
    "quote_dominant": "some trades exist, but trade_close observations are less than 20% of all candles",
    "no_trade_observations": "no trade_close observations exist",
}


METRIC_COLUMNS = [
    "market_ticker",
    "first_timestamp",
    "last_timestamp",
    "opening_probability",
    "closing_probability",
    "minimum_probability",
    "peak_probability",
    "probability_point_change",
    "absolute_probability_point_change",
    "probability_range",
    "largest_positive_move",
    "largest_positive_move_timestamp",
    "largest_negative_move",
    "largest_negative_move_timestamp",
    "observed_candle_count",
    "trade_candle_count",
    "quote_candle_count",
    "previous_trade_candle_count",
    "unavailable_price_count",
    "trade_observation_ratio",
    "price_observation_profile",
    "total_candle_volume",
    "opening_price_source",
    "closing_price_source",
]


def _none_if_na(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    return value


def classify_price_observation_profile(trade_observation_ratio: float) -> str:
    """Classify observation composition, not market quality."""
    if trade_observation_ratio >= 0.50:
        return "trade_rich"
    if trade_observation_ratio >= 0.20:
        return "mixed"
    if trade_observation_ratio > 0:
        return "quote_dominant"
    return "no_trade_observations"


def summarize_price_sources(candles_df: pd.DataFrame) -> dict[str, Any]:
    observed_candle_count = int(len(candles_df))
    if "price_source" not in candles_df.columns:
        source_counts = pd.Series(dtype="int64")
    else:
        source_counts = candles_df["price_source"].value_counts(dropna=False)

    trade_candle_count = int(source_counts.get(PRICE_SOURCE_TRADE, 0))
    quote_candle_count = int(source_counts.get(PRICE_SOURCE_QUOTE, 0))
    previous_trade_candle_count = int(source_counts.get(PRICE_SOURCE_PREVIOUS, 0))
    unavailable_price_count = int(source_counts.get(PRICE_SOURCE_UNAVAILABLE, 0))
    trade_observation_ratio = (
        trade_candle_count / observed_candle_count if observed_candle_count else 0.0
    )

    return {
        "observed_candle_count": observed_candle_count,
        "trade_candle_count": trade_candle_count,
        "quote_candle_count": quote_candle_count,
        "previous_trade_candle_count": previous_trade_candle_count,
        "unavailable_price_count": unavailable_price_count,
        "trade_observation_ratio": trade_observation_ratio,
        "price_observation_profile": classify_price_observation_profile(
            trade_observation_ratio
        ),
    }


def calculate_market_metrics(candles_df: pd.DataFrame) -> dict[str, Any]:
    """Calculate one market's deterministic probability metrics from supplied candles.

    Probability calculations ignore null yes_price rows. Consecutive movement uses
    consecutive valid yes_price observations, not elapsed time. total_candle_volume
    is the sum of normalized candle volume values and is not labeled dollar volume.
    """
    if candles_df.empty:
        market_ticker = None
    elif "market_ticker" in candles_df.columns:
        market_ticker = candles_df["market_ticker"].iloc[0]
    else:
        market_ticker = None

    empty_record = {
        "market_ticker": market_ticker,
        "first_timestamp": None,
        "last_timestamp": None,
        "opening_probability": None,
        "closing_probability": None,
        "minimum_probability": None,
        "peak_probability": None,
        "probability_point_change": None,
        "absolute_probability_point_change": None,
        "probability_range": None,
        "largest_positive_move": None,
        "largest_positive_move_timestamp": None,
        "largest_negative_move": None,
        "largest_negative_move_timestamp": None,
        "total_candle_volume": 0.0,
        "opening_price_source": None,
        "closing_price_source": None,
    }

    if candles_df.empty:
        return {**empty_record, **summarize_price_sources(candles_df)}

    sorted_df = candles_df.sort_values("timestamp").reset_index(drop=True)
    source_summary = summarize_price_sources(sorted_df)
    total_candle_volume = float(
        pd.to_numeric(sorted_df.get("volume", pd.Series(dtype="float64")), errors="coerce")
        .fillna(0)
        .sum()
    )

    valid = sorted_df[sorted_df["yes_price"].notna()].copy()
    if valid.empty:
        return {
            **empty_record,
            **source_summary,
            "market_ticker": market_ticker,
            "first_timestamp": _none_if_na(sorted_df["timestamp"].min()),
            "last_timestamp": _none_if_na(sorted_df["timestamp"].max()),
            "total_candle_volume": total_candle_volume,
        }

    opening_row = valid.iloc[0]
    closing_row = valid.iloc[-1]
    opening_probability = float(opening_row["yes_price"])
    closing_probability = float(closing_row["yes_price"])
    minimum_probability = float(valid["yes_price"].min())
    peak_probability = float(valid["yes_price"].max())
    probability_point_change = closing_probability - opening_probability
    probability_range = peak_probability - minimum_probability

    moves = valid["yes_price"].astype(float).diff()
    positive_moves = moves[moves > 0]
    negative_moves = moves[moves < 0]

    if positive_moves.empty:
        largest_positive_move = None
        largest_positive_move_timestamp = None
    else:
        positive_index = positive_moves.idxmax()
        largest_positive_move = float(positive_moves.loc[positive_index])
        largest_positive_move_timestamp = _none_if_na(
            valid.loc[positive_index, "timestamp"]
        )

    if negative_moves.empty:
        largest_negative_move = None
        largest_negative_move_timestamp = None
    else:
        negative_index = negative_moves.idxmin()
        largest_negative_move = float(negative_moves.loc[negative_index])
        largest_negative_move_timestamp = _none_if_na(
            valid.loc[negative_index, "timestamp"]
        )

    return {
        "market_ticker": market_ticker,
        "first_timestamp": _none_if_na(sorted_df["timestamp"].min()),
        "last_timestamp": _none_if_na(sorted_df["timestamp"].max()),
        "opening_probability": opening_probability,
        "closing_probability": closing_probability,
        "minimum_probability": minimum_probability,
        "peak_probability": peak_probability,
        "probability_point_change": probability_point_change,
        "absolute_probability_point_change": abs(probability_point_change),
        "probability_range": probability_range,
        "largest_positive_move": largest_positive_move,
        "largest_positive_move_timestamp": largest_positive_move_timestamp,
        "largest_negative_move": largest_negative_move,
        "largest_negative_move_timestamp": largest_negative_move_timestamp,
        **source_summary,
        "total_candle_volume": total_candle_volume,
        "opening_price_source": opening_row.get("price_source"),
        "closing_price_source": closing_row.get("price_source"),
    }


def calculate_metrics_for_groups(candles_df: pd.DataFrame) -> pd.DataFrame:
    records = [
        calculate_market_metrics(group)
        for _market_ticker, group in candles_df.groupby("market_ticker", sort=True)
    ]
    return pd.DataFrame(records, columns=METRIC_COLUMNS)
