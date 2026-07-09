from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PROCESSED_DATA_DIR
from src.analytics.market_movers import (
    ANALYTICS_COLUMNS,
    biggest_negative_movers,
    biggest_positive_movers,
    calculate_market_analytics,
    most_volatile_markets,
)
from src.analytics.market_metrics import calculate_market_metrics


MARKETS_PARQUET = PROCESSED_DATA_DIR / "markets" / "markets.parquet"
CANDLES_PARQUET = PROCESSED_DATA_DIR / "candles" / "candles.parquet"
MARKET_METRICS_PARQUET = PROCESSED_DATA_DIR / "markets" / "market_metrics.parquet"
EXAMPLE_EVENT_TICKER = "KXWCMENTION-26JUL09FRAMAR"


def build_all_market_metrics(markets_df: pd.DataFrame, candles_df: pd.DataFrame) -> pd.DataFrame:
    market_lookup = markets_df.set_index("market_ticker", drop=False)
    rows = []
    for market_ticker, candle_group in candles_df.groupby("market_ticker", sort=True):
        if market_ticker not in market_lookup.index:
            continue
        market = market_lookup.loc[market_ticker]
        metrics = calculate_market_metrics(candle_group)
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


def print_movers(title: str, df: pd.DataFrame) -> None:
    print(title)
    columns = [
        "mention_label",
        "opening_probability",
        "closing_probability",
        "probability_point_change",
        "probability_range",
        "trade_observation_ratio",
    ]
    if df.empty:
        print("  none")
        return
    print(df[columns].to_string(index=False))


def main() -> None:
    start = time.perf_counter()
    markets_df = pd.read_parquet(MARKETS_PARQUET)
    candles_df = pd.read_parquet(CANDLES_PARQUET)

    metrics_df = build_all_market_metrics(markets_df, candles_df)
    MARKET_METRICS_PARQUET.parent.mkdir(parents=True, exist_ok=True)
    metrics_df.to_parquet(MARKET_METRICS_PARQUET, index=False)
    runtime_seconds = time.perf_counter() - start

    readback = pd.read_parquet(MARKET_METRICS_PARQUET)
    print("MentionBook analytics build complete")
    print()
    print(f"market metrics rows: {len(readback)}")
    print(f"market metrics columns: {list(readback.columns)}")
    print(f"build runtime seconds: {runtime_seconds:.2f}")
    print()
    print("price_observation_profile distribution:")
    print(readback["price_observation_profile"].value_counts().to_string())
    print()

    example_analytics = calculate_market_analytics(
        markets_df, candles_df, event_ticker=EXAMPLE_EVENT_TICKER
    )
    print(f"example event ticker: {EXAMPLE_EVENT_TICKER}")
    print(f"number of mention markets: {len(example_analytics)}")
    print()
    print_movers("top 5 positive movers:", biggest_positive_movers(example_analytics, top_n=5))
    print()
    print_movers("top 5 negative movers:", biggest_negative_movers(example_analytics, top_n=5))
    print()
    print_movers("top 5 most volatile markets:", most_volatile_markets(example_analytics, top_n=5))


if __name__ == "__main__":
    main()
