from __future__ import annotations

from typing import Any

import pandas as pd

from config.settings import (
    KALSHI_SERIES_TICKER,
    LIVE_DATA_FRESH_SECONDS,
    LIVE_DATA_WARNING_SECONDS,
)
from src.api.kalshi_client import KalshiClient
from src.utils.datetime_utils import humanize_seconds, seconds_between, to_utc_timestamp, utc_now


LIVE_ACTIVE_STATUSES = {"active"}


def _to_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    number = pd.to_numeric(value, errors="coerce")
    if pd.isna(number):
        return None
    return float(number)


def _to_utc(value: Any) -> pd.Timestamp | None:
    if value in (None, ""):
        return None
    return to_utc_timestamp(value)


def _mention_label(market: dict[str, Any]) -> str | None:
    if market.get("yes_sub_title"):
        return str(market["yes_sub_title"])
    custom_strike = market.get("custom_strike")
    if isinstance(custom_strike, dict) and custom_strike.get("Word"):
        return str(custom_strike["Word"])
    return market.get("title")


def _current_yes_probability(market: dict[str, Any]) -> tuple[float | None, str | None]:
    last_price = _to_number(market.get("last_price_dollars"))
    if last_price is not None:
        return last_price, "last_price"

    yes_bid = _to_number(market.get("yes_bid_dollars"))
    yes_ask = _to_number(market.get("yes_ask_dollars"))
    if yes_bid is not None and yes_ask is not None:
        return (yes_bid + yes_ask) / 2, "bid_ask_midpoint"

    return None, None


def normalize_live_market(
    market: dict[str, Any],
    *,
    fetched_at: pd.Timestamp | None = None,
) -> dict[str, Any]:
    fetched = fetched_at or utc_now()
    current_probability, probability_source = _current_yes_probability(market)
    return {
        "market_ticker": market.get("ticker"),
        "event_ticker": market.get("event_ticker"),
        "mention_label": _mention_label(market),
        "status": market.get("status"),
        "result": market.get("result"),
        "last_price": _to_number(market.get("last_price_dollars")),
        "yes_bid": _to_number(market.get("yes_bid_dollars")),
        "yes_ask": _to_number(market.get("yes_ask_dollars")),
        "no_bid": _to_number(market.get("no_bid_dollars")),
        "no_ask": _to_number(market.get("no_ask_dollars")),
        "volume": _to_number(market.get("volume_fp")),
        "volume_24h": _to_number(market.get("volume_24h_fp")),
        "open_interest": _to_number(market.get("open_interest_fp")),
        "liquidity": _to_number(market.get("liquidity_dollars")),
        "updated_time": _to_utc(market.get("updated_time")),
        "fetched_at": fetched,
        "source": "kalshi_live_api",
        "current_yes_probability": current_probability,
        "current_probability_source": probability_source,
    }


def get_live_market_state(
    client: KalshiClient,
    market_ticker: str,
    *,
    fetched_at: pd.Timestamp | None = None,
) -> dict[str, Any]:
    response = client.get_market(market_ticker)
    return normalize_live_market(response["market"], fetched_at=fetched_at)


def get_live_event_state(
    client: KalshiClient,
    event_ticker: str,
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
    fetched_at: pd.Timestamp | None = None,
) -> pd.DataFrame:
    fetched = fetched_at or utc_now()
    markets = client.list_markets(event_ticker)
    records = [
        normalize_live_market({**market, "series_ticker": series_ticker}, fetched_at=fetched)
        for market in markets
    ]
    return pd.DataFrame(records)


def event_supports_live_state(markets_df: pd.DataFrame) -> bool:
    """Live state is eligible when any mapped event market has observed active status."""
    if markets_df.empty or "status" not in markets_df.columns:
        return False
    statuses = {str(status).casefold() for status in markets_df["status"].dropna()}
    return bool(statuses & LIVE_ACTIVE_STATUSES)


def classify_snapshot_freshness(
    fetched_at: Any,
    *,
    now: Any | None = None,
) -> dict[str, Any]:
    current_time = to_utc_timestamp(now) if now is not None else utc_now()
    fetched = to_utc_timestamp(fetched_at)
    age = seconds_between(current_time, fetched)
    if age is None:
        label = "stale"
    elif age <= LIVE_DATA_FRESH_SECONDS:
        label = "fresh"
    elif age <= LIVE_DATA_WARNING_SECONDS:
        label = "aging"
    else:
        label = "stale"

    if label == "fresh":
        message = f"Live snapshot fetched {humanize_seconds(age)} ago"
    elif label == "aging":
        message = f"Snapshot aging - fetched {humanize_seconds(age)} ago"
    else:
        message = f"Stale snapshot - fetched {humanize_seconds(age)} ago"

    return {
        "freshness": label,
        "data_age_seconds": age,
        "message": message,
    }
