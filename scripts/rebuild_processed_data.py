from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PROCESSED_DATA_DIR
from src.ingestion.discover_events import load_raw_events
from src.ingestion.ingest_candles import load_raw_candles
from src.ingestion.ingest_markets import load_raw_markets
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

    raw_events = load_raw_events()
    events_df = normalize_events(raw_events.get("events", []))
    save_events_parquet(events_df, EVENTS_PARQUET)

    raw_markets = load_raw_markets()
    markets_df = normalize_markets(
        raw_markets.get("markets", []),
        series_ticker=raw_markets.get("series_ticker"),
    )
    save_markets_parquet(markets_df, MARKETS_PARQUET)

    raw_candles = load_raw_candles()
    candles_df = normalize_candles(raw_candles)
    save_candles_parquet(candles_df, CANDLES_PARQUET)

    print("MentionBook processed data rebuilt")
    print()
    for label, path in [
        ("events", EVENTS_PARQUET),
        ("markets", MARKETS_PARQUET),
        ("candles", CANDLES_PARQUET),
    ]:
        df = pd.read_parquet(path)
        print(f"{label} parquet rows: {len(df)}")
        print(f"{label} parquet columns: {list(df.columns)}")
        print(f"{label} sample: {df.head(2).to_dict('records')}")
        print()


if __name__ == "__main__":
    main()
