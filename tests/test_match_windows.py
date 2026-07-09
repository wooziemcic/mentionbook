from __future__ import annotations

import pandas as pd

from src.ui.match_windows import (
    FULL_HISTORY_VIEW,
    MATCH_VIEW,
    available_timeline_views,
    default_timeline_view,
    filter_candles_for_timeline_view,
    get_match_window,
    is_complete_match_window,
    parse_match_window_record,
)
from src.utils.datetime_utils import format_new_york_datetime


def _complete_window() -> dict:
    return parse_match_window_record(
        {
            "match_id": "test_match",
            "fifa_match_id": "400000000",
            "kickoff_time": "2026-07-04T20:00:00Z",
            "match_end_time": "2026-07-04T21:53:00Z",
            "window_source": "fixture",
            "window_status": "complete",
        }
    )


def _candles() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "market_ticker": ["M"] * 5,
            "timestamp": pd.to_datetime(
                [
                    "2026-07-04T19:59:00Z",
                    "2026-07-04T20:00:00Z",
                    "2026-07-04T20:45:00Z",
                    "2026-07-04T21:53:00Z",
                    "2026-07-04T21:54:00Z",
                ],
                utc=True,
            ),
            "yes_price": [0.1, 0.2, 0.3, 0.4, 0.5],
        }
    )


def test_complete_match_window_loads_correctly() -> None:
    window = _complete_window()
    assert window["match_id"] == "test_match"
    assert window["fifa_match_id"] == "400000000"
    assert is_complete_match_window(window)


def test_match_window_timestamps_remain_utc_aware() -> None:
    window = _complete_window()
    assert str(window["kickoff_time"].tzinfo) == "UTC"
    assert str(window["match_end_time"].tzinfo) == "UTC"


def test_match_view_filters_before_and_after_boundaries() -> None:
    filtered = filter_candles_for_timeline_view(_candles(), _complete_window(), MATCH_VIEW)
    assert filtered["yes_price"].tolist() == [0.2, 0.3, 0.4]


def test_match_view_includes_kickoff_during_and_match_end() -> None:
    filtered = filter_candles_for_timeline_view(_candles(), _complete_window(), MATCH_VIEW)
    assert pd.Timestamp("2026-07-04T20:00:00Z") in set(filtered["timestamp"])
    assert pd.Timestamp("2026-07-04T20:45:00Z") in set(filtered["timestamp"])
    assert pd.Timestamp("2026-07-04T21:53:00Z") in set(filtered["timestamp"])


def test_full_history_view_remains_unfiltered() -> None:
    filtered = filter_candles_for_timeline_view(_candles(), _complete_window(), FULL_HISTORY_VIEW)
    assert filtered["yes_price"].tolist() == [0.1, 0.2, 0.3, 0.4, 0.5]


def test_kickoff_only_window_does_not_claim_match_filtering() -> None:
    window = parse_match_window_record(
        {
            "match_id": "test_match",
            "kickoff_time": "2026-07-04T20:00:00Z",
            "match_end_time": None,
            "window_status": "kickoff_only",
            "window_source": "fixture",
        }
    )
    assert not is_complete_match_window(window)
    assert available_timeline_views(window) == [FULL_HISTORY_VIEW]
    assert default_timeline_view(window) == FULL_HISTORY_VIEW
    filtered = filter_candles_for_timeline_view(_candles(), window, MATCH_VIEW)
    assert filtered["yes_price"].tolist() == [0.1, 0.2, 0.3, 0.4, 0.5]


def test_missing_window_falls_back_to_full_history() -> None:
    assert available_timeline_views(None) == [FULL_HISTORY_VIEW]
    assert default_timeline_view(None) == FULL_HISTORY_VIEW
    filtered = filter_candles_for_timeline_view(_candles(), None, MATCH_VIEW)
    assert filtered["yes_price"].tolist() == [0.1, 0.2, 0.3, 0.4, 0.5]


def test_source_kickoff_window_loads_with_aware_timestamp() -> None:
    window = get_match_window("qf_01")
    assert window is not None
    assert window["window_status"] == "kickoff_only"
    assert str(window["kickoff_time"].tzinfo) == "UTC"


def test_new_york_display_conversion_remains_correct() -> None:
    assert (
        format_new_york_datetime(pd.Timestamp("2026-07-04T20:00:00Z"))
        == "Jul 04, 2026 - 04:00 PM EDT"
    )
