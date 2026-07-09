from __future__ import annotations

from typing import Any

import pandas as pd

from src.utils.datetime_utils import to_utc_timestamp


def to_unix_seconds(value: Any) -> int:
    timestamp = to_utc_timestamp(value)
    if timestamp is None:
        raise ValueError("Cannot convert null timestamp to Unix seconds")
    return int(timestamp.timestamp())


def utc_timestamp(value: Any) -> pd.Timestamp | None:
    return to_utc_timestamp(value)
