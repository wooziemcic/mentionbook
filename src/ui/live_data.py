from __future__ import annotations

import pandas as pd
import streamlit as st

from config.settings import LIVE_DATA_CACHE_TTL_SECONDS
from src.api.kalshi_client import KalshiClient
from src.live.integrity import compare_live_to_local
from src.live.market_state import (
    classify_snapshot_freshness,
    get_live_event_state,
    get_live_market_state,
)


@st.cache_data(ttl=LIVE_DATA_CACHE_TTL_SECONDS, show_spinner=False)
def load_live_event_state(event_ticker: str) -> pd.DataFrame:
    with KalshiClient() as client:
        return get_live_event_state(client, event_ticker)


@st.cache_data(ttl=LIVE_DATA_CACHE_TTL_SECONDS, show_spinner=False)
def load_live_market_state(market_ticker: str) -> dict:
    with KalshiClient() as client:
        return get_live_market_state(client, market_ticker)


def clear_live_caches() -> None:
    load_live_event_state.clear()
    load_live_market_state.clear()


def live_snapshot_metadata(live_state_df: pd.DataFrame) -> dict:
    if live_state_df.empty or "fetched_at" not in live_state_df.columns:
        return {
            "fetched_at": None,
            "freshness": "stale",
            "data_age_seconds": None,
            "message": "Live snapshot unavailable",
        }
    fetched_at = live_state_df["fetched_at"].dropna().min()
    return {"fetched_at": fetched_at, **classify_snapshot_freshness(fetched_at)}


def live_local_comparison_for_event(
    event_metrics_df: pd.DataFrame,
    live_state_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    return compare_live_to_local(event_metrics_df, live_state_df)
