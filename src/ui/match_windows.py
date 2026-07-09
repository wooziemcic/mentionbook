from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from src.utils.datetime_utils import to_utc_timestamp


MATCH_WINDOWS_PATH = Path("data/source/tournament/match_windows.json")
MATCH_VIEW = "MATCH"
FULL_HISTORY_VIEW = "FULL HISTORY"


def parse_match_window_record(record: dict[str, Any]) -> dict[str, Any]:
    kickoff_time = to_utc_timestamp(record.get("kickoff_time"))
    match_end_time = to_utc_timestamp(record.get("match_end_time"))
    return {
        "match_id": record.get("match_id"),
        "fifa_match_id": record.get("fifa_match_id"),
        "kickoff_time": kickoff_time,
        "match_end_time": match_end_time,
        "window_source": record.get("window_source"),
        "window_status": record.get("window_status", "unavailable"),
    }


@lru_cache(maxsize=1)
def load_match_windows() -> dict[str, dict[str, Any]]:
    if not MATCH_WINDOWS_PATH.exists():
        return {}
    payload = json.loads(MATCH_WINDOWS_PATH.read_text(encoding="utf-8"))
    return {
        str(window["match_id"]): parse_match_window_record(window)
        for window in payload.get("windows", [])
    }


def get_match_window(match_id: str | None) -> dict[str, Any] | None:
    if not match_id:
        return None
    return load_match_windows().get(str(match_id))


def is_complete_match_window(window: dict[str, Any] | None) -> bool:
    return bool(
        window
        and window.get("window_status") == "complete"
        and window.get("kickoff_time") is not None
        and window.get("match_end_time") is not None
    )


def available_timeline_views(window: dict[str, Any] | None) -> list[str]:
    if is_complete_match_window(window):
        return [MATCH_VIEW, FULL_HISTORY_VIEW]
    return [FULL_HISTORY_VIEW]


def default_timeline_view(window: dict[str, Any] | None) -> str:
    return MATCH_VIEW if is_complete_match_window(window) else FULL_HISTORY_VIEW


def filter_candles_for_timeline_view(
    candles: pd.DataFrame,
    window: dict[str, Any] | None,
    view: str,
) -> pd.DataFrame:
    if view != MATCH_VIEW or not is_complete_match_window(window):
        return candles.copy()
    kickoff_time = window["kickoff_time"]
    match_end_time = window["match_end_time"]
    timestamps = pd.to_datetime(candles["timestamp"], utc=True)
    mask = (timestamps >= kickoff_time) & (timestamps <= match_end_time)
    return candles.loc[mask].copy()


def match_window_counts() -> dict[str, int]:
    counts = {"complete": 0, "kickoff_only": 0, "unavailable": 0}
    for window in load_match_windows().values():
        status = str(window.get("window_status") or "unavailable")
        counts[status] = counts.get(status, 0) + 1
    return counts
