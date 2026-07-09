from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from config.settings import DISPLAY_TIMEZONE


NEW_YORK_TZ = ZoneInfo(DISPLAY_TIMEZONE)


def is_null_timestamp(value: Any) -> bool:
    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def to_utc_timestamp(value: Any, *, assume_naive_utc: bool = False) -> pd.Timestamp | None:
    """Return a UTC-aware timestamp.

    Naive datetimes are rejected unless assume_naive_utc is explicitly true.
    """
    if is_null_timestamp(value):
        return None
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        if not assume_naive_utc:
            raise ValueError("Naive datetimes must not be silently treated as UTC")
        timestamp = timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def to_new_york_time(value: Any, *, assume_naive_utc: bool = False) -> pd.Timestamp | None:
    timestamp = to_utc_timestamp(value, assume_naive_utc=assume_naive_utc)
    if timestamp is None:
        return None
    return timestamp.tz_convert(NEW_YORK_TZ)


def format_new_york_datetime(
    value: Any,
    *,
    include_year: bool = True,
    include_seconds: bool = False,
    date_only: bool = False,
    assume_naive_utc: bool = False,
) -> str:
    ny_time = to_new_york_time(value, assume_naive_utc=assume_naive_utc)
    if ny_time is None:
        return "TBD"
    if date_only:
        return ny_time.strftime("%b %d, %Y") if include_year else ny_time.strftime("%b %d")
    time_format = "%I:%M:%S %p %Z" if include_seconds else "%I:%M %p %Z"
    date_format = "%b %d, %Y" if include_year else "%b %d"
    return f"{ny_time.strftime(date_format)} - {ny_time.strftime(time_format)}"


def utc_now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def seconds_between(later: Any, earlier: Any) -> float | None:
    later_ts = to_utc_timestamp(later)
    earlier_ts = to_utc_timestamp(earlier)
    if later_ts is None or earlier_ts is None:
        return None
    return float((later_ts - earlier_ts).total_seconds())


def humanize_seconds(seconds: float | int | None) -> str:
    if seconds is None:
        return "unknown age"
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds}s"
    minutes, remaining_seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {remaining_seconds}s"
    hours, remaining_minutes = divmod(minutes, 60)
    return f"{hours}h {remaining_minutes}m"
