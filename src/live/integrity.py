from __future__ import annotations

from typing import Any

import pandas as pd

from src.utils.datetime_utils import seconds_between, to_utc_timestamp


PROBABILITY_FIELDS = [
    "last_price",
    "yes_bid",
    "yes_ask",
    "no_bid",
    "no_ask",
    "current_yes_probability",
]


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def validate_live_market_record(
    live_record: dict[str, Any] | pd.Series,
    *,
    local_record: dict[str, Any] | pd.Series | None = None,
    request_started_at: Any | None = None,
) -> list[str]:
    live = dict(live_record)
    local = dict(local_record) if local_record is not None else None
    warnings: list[str] = []

    if not live.get("market_ticker"):
        warnings.append("missing market_ticker")
    if local and live.get("market_ticker") != local.get("market_ticker"):
        warnings.append("market ticker mismatch")
    if local and live.get("event_ticker") != local.get("event_ticker"):
        warnings.append("event ticker mismatch")

    for field in PROBABILITY_FIELDS:
        value = live.get(field)
        if _is_missing(value):
            continue
        if not 0 <= float(value) <= 1:
            warnings.append(f"{field} outside 0.0-1.0 range")

    if not _is_missing(live.get("yes_bid")) and not _is_missing(live.get("yes_ask")):
        if float(live["yes_bid"]) > float(live["yes_ask"]):
            warnings.append("yes_bid greater than yes_ask")
    if not _is_missing(live.get("no_bid")) and not _is_missing(live.get("no_ask")):
        if float(live["no_bid"]) > float(live["no_ask"]):
            warnings.append("no_bid greater than no_ask")

    for field in ["fetched_at", "updated_time"]:
        if live.get(field) is None:
            continue
        try:
            to_utc_timestamp(live[field])
        except ValueError:
            warnings.append(f"{field} is not timezone aware")

    if request_started_at is not None and live.get("fetched_at") is not None:
        delta = seconds_between(live["fetched_at"], request_started_at)
        if delta is not None and delta < -5:
            warnings.append("fetched_at is before request start time")

    return warnings


def compare_live_to_local(
    local_metrics_df: pd.DataFrame,
    live_state_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    local = local_metrics_df[
        [
            "market_ticker",
            "event_ticker",
            "mention_label",
            "closing_probability",
            "last_timestamp",
        ]
    ].rename(
        columns={
            "closing_probability": "local_latest_probability",
            "last_timestamp": "local_latest_timestamp",
        }
    )
    live = live_state_df[
        [
            "market_ticker",
            "current_yes_probability",
            "current_probability_source",
            "fetched_at",
        ]
    ].rename(
        columns={
            "current_yes_probability": "live_probability",
            "current_probability_source": "live_probability_source",
            "fetched_at": "live_fetched_at",
        }
    )

    comparison = local.merge(live, on="market_ticker", how="outer", indicator=True)
    comparison["difference"] = (
        comparison["live_probability"] - comparison["local_latest_probability"]
    )
    comparison["missing_live"] = comparison["_merge"] == "left_only"
    comparison["missing_local"] = comparison["_merge"] == "right_only"
    comparison = comparison.drop(columns=["_merge"])

    compared = comparison[comparison["difference"].notna()]
    summary = {
        "markets_compared": int(len(compared)),
        "markets_missing_live": int(comparison["missing_live"].sum()),
        "markets_missing_local": int(comparison["missing_local"].sum()),
        "largest_positive_difference": (
            float(compared["difference"].max()) if not compared.empty else None
        ),
        "largest_negative_difference": (
            float(compared["difference"].min()) if not compared.empty else None
        ),
    }
    return comparison, summary
