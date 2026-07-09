from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from config.settings import PROCESSED_DATA_DIR


EVENTS_PATH = PROCESSED_DATA_DIR / "markets" / "events.parquet"
MARKETS_PATH = PROCESSED_DATA_DIR / "markets" / "markets.parquet"
CANDLES_PATH = PROCESSED_DATA_DIR / "candles" / "candles.parquet"
METRICS_PATH = PROCESSED_DATA_DIR / "markets" / "market_metrics.parquet"


@dataclass(frozen=True)
class LocalSyncState:
    events: pd.DataFrame
    markets: pd.DataFrame
    candles: pd.DataFrame
    market_metrics: pd.DataFrame
    candle_state: pd.DataFrame

    @property
    def event_tickers(self) -> set[str]:
        return set(self.events["event_ticker"].dropna().astype(str))

    @property
    def market_tickers(self) -> set[str]:
        return set(self.markets["market_ticker"].dropna().astype(str))


def load_candle_state(candles_df: pd.DataFrame) -> pd.DataFrame:
    if candles_df.empty:
        return pd.DataFrame(
            columns=[
                "market_ticker",
                "first_local_candle_ts",
                "last_local_candle_ts",
                "local_candle_count",
            ]
        )
    grouped = (
        candles_df.groupby("market_ticker", as_index=False)
        .agg(
            first_local_candle_ts=("timestamp", "min"),
            last_local_candle_ts=("timestamp", "max"),
            local_candle_count=("timestamp", "size"),
        )
        .sort_values("market_ticker")
        .reset_index(drop=True)
    )
    return grouped


def inspect_local_state(
    *,
    events_path: Path = EVENTS_PATH,
    markets_path: Path = MARKETS_PATH,
    candles_path: Path = CANDLES_PATH,
    metrics_path: Path = METRICS_PATH,
) -> LocalSyncState:
    events = pd.read_parquet(events_path)
    markets = pd.read_parquet(markets_path)
    candles = pd.read_parquet(candles_path)
    metrics = pd.read_parquet(metrics_path)
    candle_state = load_candle_state(candles)
    return LocalSyncState(events, markets, candles, metrics, candle_state)
