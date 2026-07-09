from __future__ import annotations

from pathlib import Path
import json

import pandas as pd
import pyarrow.dataset as ds
import streamlit as st

from config.settings import PROCESSED_DATA_DIR, SYNC_STATE_PATH


KNOCKOUT_MATCHES_PATH = PROCESSED_DATA_DIR / "tournament" / "knockout_matches.parquet"
MARKETS_PATH = PROCESSED_DATA_DIR / "markets" / "markets.parquet"
MARKET_METRICS_PATH = PROCESSED_DATA_DIR / "markets" / "market_metrics.parquet"
CANDLES_PATH = PROCESSED_DATA_DIR / "candles" / "candles.parquet"

CANDLE_COLUMNS = [
    "market_ticker",
    "timestamp",
    "yes_price",
    "price_source",
    "yes_bid_close",
    "yes_ask_close",
    "volume",
    "open_interest",
]


def dataset_version() -> str:
    if not SYNC_STATE_PATH.exists():
        return "initial"
    try:
        payload = json.loads(SYNC_STATE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return str(SYNC_STATE_PATH.stat().st_mtime_ns)
    return str(payload.get("sync_run_id") or payload.get("last_successful_sync_at") or "initial")


@st.cache_data(show_spinner=False)
def _load_knockout_matches(_version: str) -> pd.DataFrame:
    return pd.read_parquet(KNOCKOUT_MATCHES_PATH)


def load_knockout_matches() -> pd.DataFrame:
    return _load_knockout_matches(dataset_version())


@st.cache_data(show_spinner=False)
def _load_markets(_version: str) -> pd.DataFrame:
    return pd.read_parquet(MARKETS_PATH)


def load_markets() -> pd.DataFrame:
    return _load_markets(dataset_version())


@st.cache_data(show_spinner=False)
def _load_market_metrics(_version: str) -> pd.DataFrame:
    return pd.read_parquet(MARKET_METRICS_PATH)


def load_market_metrics() -> pd.DataFrame:
    return _load_market_metrics(dataset_version())


def _read_candles_filtered(market_tickers: tuple[str, ...]) -> pd.DataFrame:
    if not market_tickers:
        return pd.DataFrame(columns=CANDLE_COLUMNS)
    dataset = ds.dataset(Path(CANDLES_PATH), format="parquet")
    table = dataset.to_table(
        columns=CANDLE_COLUMNS,
        filter=ds.field("market_ticker").isin(list(market_tickers)),
    )
    return table.to_pandas()


@st.cache_data(show_spinner=False)
def _load_market_candles(market_ticker: str, _version: str) -> pd.DataFrame:
    candles = _read_candles_filtered((market_ticker,))
    return candles.sort_values("timestamp").reset_index(drop=True)


def load_market_candles(market_ticker: str) -> pd.DataFrame:
    return _load_market_candles(market_ticker, dataset_version())


@st.cache_data(show_spinner=False)
def _load_event_candles(market_tickers: tuple[str, ...], _version: str) -> pd.DataFrame:
    candles = _read_candles_filtered(tuple(sorted(market_tickers)))
    return candles.sort_values(["market_ticker", "timestamp"]).reset_index(drop=True)


def load_event_candles(market_tickers: tuple[str, ...]) -> pd.DataFrame:
    return _load_event_candles(tuple(sorted(market_tickers)), dataset_version())


def get_match(match_id: str | None = None, event_ticker: str | None = None) -> pd.Series | None:
    matches = load_knockout_matches()
    if match_id:
        rows = matches[matches["match_id"] == match_id]
    elif event_ticker:
        rows = matches[matches["kalshi_event_ticker"] == event_ticker]
    else:
        return None
    if rows.empty:
        return None
    return rows.iloc[0]


def get_market(market_ticker: str) -> pd.Series | None:
    metrics = load_market_metrics()
    rows = metrics[metrics["market_ticker"] == market_ticker]
    if rows.empty:
        return None
    return rows.iloc[0]
