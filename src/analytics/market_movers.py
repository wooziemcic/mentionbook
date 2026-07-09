from __future__ import annotations

import pandas as pd

from src.analytics.market_metrics import calculate_market_metrics


MARKET_JOIN_COLUMNS = [
    "event_ticker",
    "market_ticker",
    "mention_label",
    "status",
    "result",
    "volume",
    "open_interest",
]


ANALYTICS_COLUMNS = [
    "event_ticker",
    "market_ticker",
    "mention_label",
    "status",
    "result",
    "market_volume",
    "market_open_interest",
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


def calculate_market_analytics(
    markets_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    *,
    event_ticker: str | None = None,
) -> pd.DataFrame:
    selected_markets = markets_df.copy()
    if event_ticker is not None:
        selected_markets = selected_markets[
            selected_markets["event_ticker"] == event_ticker
        ].copy()

    selected_tickers = set(selected_markets["market_ticker"])
    selected_candles = candles_df[candles_df["market_ticker"].isin(selected_tickers)]
    grouped_candles = {
        market_ticker: group
        for market_ticker, group in selected_candles.groupby("market_ticker", sort=True)
    }

    rows = []
    for _, market in selected_markets.sort_values("market_ticker").iterrows():
        market_ticker = market["market_ticker"]
        candles = grouped_candles.get(market_ticker)
        if candles is None:
            continue
        metrics = calculate_market_metrics(candles)
        rows.append(
            {
                "event_ticker": market.get("event_ticker"),
                "market_ticker": market_ticker,
                "mention_label": market.get("mention_label"),
                "status": market.get("status"),
                "result": market.get("result"),
                "market_volume": market.get("volume"),
                "market_open_interest": market.get("open_interest"),
                **{key: value for key, value in metrics.items() if key != "market_ticker"},
            }
        )

    return pd.DataFrame(rows, columns=ANALYTICS_COLUMNS)


def _rank(
    analytics_df: pd.DataFrame,
    *,
    sort_column: str,
    ascending: bool,
    top_n: int = 5,
) -> pd.DataFrame:
    required = analytics_df[analytics_df[sort_column].notna()].copy()
    return (
        required.sort_values(
            [sort_column, "mention_label", "market_ticker"],
            ascending=[ascending, True, True],
            kind="mergesort",
        )
        .head(top_n)
        .reset_index(drop=True)
    )


def biggest_positive_movers(
    analytics_df: pd.DataFrame, *, top_n: int = 5
) -> pd.DataFrame:
    return _rank(
        analytics_df,
        sort_column="probability_point_change",
        ascending=False,
        top_n=top_n,
    )


def biggest_negative_movers(
    analytics_df: pd.DataFrame, *, top_n: int = 5
) -> pd.DataFrame:
    return _rank(
        analytics_df,
        sort_column="probability_point_change",
        ascending=True,
        top_n=top_n,
    )


def biggest_absolute_movers(
    analytics_df: pd.DataFrame, *, top_n: int = 5
) -> pd.DataFrame:
    return _rank(
        analytics_df,
        sort_column="absolute_probability_point_change",
        ascending=False,
        top_n=top_n,
    )


def most_volatile_markets(
    analytics_df: pd.DataFrame, *, top_n: int = 5
) -> pd.DataFrame:
    return _rank(
        analytics_df,
        sort_column="probability_range",
        ascending=False,
        top_n=top_n,
    )
