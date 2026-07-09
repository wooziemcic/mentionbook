from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import KALSHI_SERIES_TICKER, PROCESSED_DATA_DIR
from src.api.kalshi_client import KalshiClient
from src.ingestion.discover_events import discover_and_save_events
from src.ingestion.ingest_candles import ingest_candles_for_markets, save_raw_candles
from src.ingestion.ingest_markets import ingest_markets_for_events, save_raw_markets
from src.processing.normalize_candles import normalize_candles, save_candles_parquet
from src.processing.normalize_events import normalize_events, save_events_parquet
from src.processing.normalize_markets import normalize_markets, save_markets_parquet


EVENTS_PARQUET = PROCESSED_DATA_DIR / "markets" / "events.parquet"
MARKETS_PARQUET = PROCESSED_DATA_DIR / "markets" / "markets.parquet"
CANDLES_PARQUET = PROCESSED_DATA_DIR / "candles" / "candles.parquet"


def ensure_directories() -> None:
    for path in [
        EVENTS_PARQUET.parent,
        MARKETS_PARQUET.parent,
        CANDLES_PARQUET.parent,
    ]:
        path.mkdir(parents=True, exist_ok=True)


def main() -> None:
    ensure_directories()

    with KalshiClient() as client:
        events, raw_events_file = discover_and_save_events(
            client, series_ticker=KALSHI_SERIES_TICKER
        )
        events_df = normalize_events(events)
        save_events_parquet(events_df, EVENTS_PARQUET)

        market_result = ingest_markets_for_events(
            client, events, series_ticker=KALSHI_SERIES_TICKER
        )
        raw_markets_file = save_raw_markets(
            market_result, series_ticker=KALSHI_SERIES_TICKER
        )
        markets_df = normalize_markets(
            market_result.markets, series_ticker=KALSHI_SERIES_TICKER
        )
        save_markets_parquet(markets_df, MARKETS_PARQUET)

        candle_result = ingest_candles_for_markets(
            client, market_result.markets, series_ticker=KALSHI_SERIES_TICKER
        )
        raw_candles_file = save_raw_candles(
            candle_result, series_ticker=KALSHI_SERIES_TICKER
        )
        candles_df = normalize_candles(candle_result.market_candles)
        save_candles_parquet(candles_df, CANDLES_PARQUET)

    print("MentionBook ingestion complete")
    print()
    print(f"Events discovered: {len(events_df)}")
    print(f"Match events: {int(events_df['is_match_event'].sum())}")
    print(f"Markets discovered: {len(markets_df)}")
    print(f"Market event failures: {len(market_result.failed_events)}")
    print(f"Markets attempted for candles: {candle_result.markets_attempted}")
    print(f"Markets with candles: {candle_result.markets_with_candles}")
    print(f"Markets with zero candles: {candle_result.markets_with_zero_candles}")
    print(f"Candle failures: {len(candle_result.failed_markets)}")
    print(f"Normalized candles: {len(candles_df)}")
    print()
    print("Raw files:")
    print(f"  {raw_events_file}")
    print(f"  {raw_markets_file}")
    print(f"  {raw_candles_file}")
    print()
    print("Processed files:")
    print(f"  {EVENTS_PARQUET}")
    print(f"  {MARKETS_PARQUET}")
    print(f"  {CANDLES_PARQUET}")

    if market_result.failed_events:
        print()
        print("Failed event market fetches:")
        for ticker, error in list(market_result.failed_events.items())[:10]:
            print(f"  {ticker}: {error}")

    if candle_result.failed_markets:
        print()
        print("Failed candle fetches:")
        for ticker, error in list(candle_result.failed_markets.items())[:10]:
            print(f"  {ticker}: {error}")

    # Lightweight readback verification.
    for label, path in [
        ("events", EVENTS_PARQUET),
        ("markets", MARKETS_PARQUET),
        ("candles", CANDLES_PARQUET),
    ]:
        df = pd.read_parquet(path)
        print()
        print(f"{label} parquet rows: {len(df)}")
        print(f"{label} parquet columns: {list(df.columns)}")
        print(f"{label} sample: {df.head(2).to_dict('records')}")


if __name__ == "__main__":
    main()
