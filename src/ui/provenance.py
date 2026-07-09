from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from config.settings import KALSHI_SERIES_TICKER, RAW_DATA_DIR, SYNC_STATE_PATH
from src.ui.cards import readable_source
from src.utils.datetime_utils import format_new_york_datetime


def _read_json_timestamp(path: Path) -> str | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    return payload.get("fetch_timestamp")


def load_local_snapshot_metadata(series_ticker: str = KALSHI_SERIES_TICKER) -> dict[str, Any]:
    events_path = RAW_DATA_DIR / "events" / f"{series_ticker}_events.json"
    markets_path = RAW_DATA_DIR / "markets" / f"{series_ticker}_markets.json"
    candles_manifest = RAW_DATA_DIR / "candles" / f"{series_ticker}_candles" / "manifest.json"

    metadata = {
        "events_fetch_timestamp": _read_json_timestamp(events_path),
        "markets_fetch_timestamp": _read_json_timestamp(markets_path),
        "candles_fetch_timestamp": _read_json_timestamp(candles_manifest),
        "candles_raw_persistence": None,
        "latest_incremental_sync_at": None,
        "latest_incremental_sync_run_id": None,
    }
    if candles_manifest.exists():
        with candles_manifest.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        metadata["candles_raw_persistence"] = payload.get("raw_persistence")
    if SYNC_STATE_PATH.exists():
        with SYNC_STATE_PATH.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        metadata["latest_incremental_sync_at"] = payload.get("last_successful_sync_at")
        metadata["latest_incremental_sync_run_id"] = payload.get("sync_run_id")
    return metadata


def render_local_snapshot_note() -> None:
    metadata = load_local_snapshot_metadata()
    candle_ts = metadata.get("candles_fetch_timestamp")
    if candle_ts:
        message = (
            "Historical dataset snapshot built from Kalshi data fetched "
            f"{format_new_york_datetime(candle_ts, include_seconds=True)}."
        )
        sync_ts = metadata.get("latest_incremental_sync_at")
        if sync_ts:
            message += (
                " Latest incremental sync "
                f"{format_new_york_datetime(sync_ts, include_seconds=True)}."
            )
        st.caption(message)


def render_market_provenance(
    *,
    market_ticker: str,
    historical_timestamp: Any,
    historical_price_source: Any,
    live_state: dict[str, Any] | None = None,
) -> None:
    with st.expander("DATA METHODOLOGY & PROVENANCE", expanded=False):
        st.write(f"Market ticker: `{market_ticker}`")
        st.write("Historical source: Local normalized Kalshi candlesticks")
        st.write(
            "Historical timestamp: "
            f"{format_new_york_datetime(historical_timestamp, include_seconds=True)}"
        )
        st.write(f"Historical price source: {readable_source(historical_price_source)}")
        if live_state:
            st.write(f"Live source: {live_state.get('source', 'kalshi_live_api')}")
            st.write(
                "Live fetched: "
                f"{format_new_york_datetime(live_state.get('fetched_at'), include_seconds=True)}"
            )
            st.write(
                "Kalshi market updated: "
                f"{format_new_york_datetime(live_state.get('updated_time'), include_seconds=True)}"
            )
