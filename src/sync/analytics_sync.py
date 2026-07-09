from __future__ import annotations

from typing import Iterable

import pandas as pd

from src.analytics.market_metrics import calculate_market_metrics
from src.analytics.market_movers import ANALYTICS_COLUMNS
from src.sync.merge import MergeResult, merge_market_metrics


def build_metric_rows_for_markets(
    markets_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    market_tickers: Iterable[str],
) -> pd.DataFrame:
    tickers = sorted(set(str(ticker) for ticker in market_tickers if ticker))
    if not tickers:
        return pd.DataFrame(columns=ANALYTICS_COLUMNS)

    market_lookup = markets_df.set_index("market_ticker", drop=False)
    selected_candles = candles_df[candles_df["market_ticker"].isin(tickers)]
    grouped = {
        ticker: group
        for ticker, group in selected_candles.groupby("market_ticker", sort=True)
    }

    rows = []
    for ticker in tickers:
        if ticker not in market_lookup.index:
            continue
        market = market_lookup.loc[ticker]
        candles = grouped.get(ticker, selected_candles.iloc[0:0])
        metrics = calculate_market_metrics(candles)
        metric_payload = {key: value for key, value in metrics.items() if key != "market_ticker"}
        if candles.empty:
            metric_payload["market_ticker"] = ticker
        rows.append(
            {
                "event_ticker": market.get("event_ticker"),
                "market_ticker": ticker,
                "mention_label": market.get("mention_label"),
                "status": market.get("status"),
                "result": market.get("result"),
                "market_volume": market.get("volume"),
                "market_open_interest": market.get("open_interest"),
                **metric_payload,
            }
        )
    return pd.DataFrame(rows, columns=ANALYTICS_COLUMNS)


def refresh_market_metrics(
    existing_metrics_df: pd.DataFrame,
    markets_df: pd.DataFrame,
    candles_df: pd.DataFrame,
    *,
    analytics_affected: Iterable[str],
    metadata_affected: Iterable[str],
) -> tuple[pd.DataFrame, MergeResult, list[str]]:
    affected = sorted(
        set(str(ticker) for ticker in analytics_affected)
        | set(str(ticker) for ticker in metadata_affected)
    )
    rows = build_metric_rows_for_markets(markets_df, candles_df, affected)
    merge_result = merge_market_metrics(existing_metrics_df, rows)
    return merge_result.dataframe, merge_result, affected
