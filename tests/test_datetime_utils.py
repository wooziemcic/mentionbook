from __future__ import annotations

import pandas as pd
import pytest

from src.utils.datetime_utils import format_new_york_datetime, to_new_york_time


def test_utc_to_new_york_summer_displays_edt() -> None:
    displayed = format_new_york_datetime(
        pd.Timestamp("2026-07-09T20:00:00Z"), include_seconds=True
    )

    assert displayed == "Jul 09, 2026 - 04:00:00 PM EDT"


def test_utc_to_new_york_winter_displays_est() -> None:
    displayed = format_new_york_datetime(
        pd.Timestamp("2026-01-09T17:00:00Z"), include_seconds=True
    )

    assert displayed == "Jan 09, 2026 - 12:00:00 PM EST"


def test_null_timestamp_handling() -> None:
    assert to_new_york_time(None) is None
    assert format_new_york_datetime(None) == "TBD"


def test_timezone_aware_timestamp_preserved_and_converted() -> None:
    converted = to_new_york_time(pd.Timestamp("2026-07-09T20:00:00Z"))

    assert converted is not None
    assert converted.tzinfo is not None
    assert converted.strftime("%Z") == "EDT"


def test_naive_datetime_is_rejected_by_default() -> None:
    with pytest.raises(ValueError):
        to_new_york_time(pd.Timestamp("2026-07-09 20:00:00"))
