from __future__ import annotations

import json
from pathlib import Path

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


MATCH_WINDOWS_SOURCE = Path("data/source/tournament/match_windows.json")
KNOCKOUT_SOURCE = Path("data/source/tournament/knockout_matches.json")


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


def test_source_windows_cover_every_maintained_knockout_slot() -> None:
    windows_payload = json.loads(MATCH_WINDOWS_SOURCE.read_text(encoding="utf-8"))
    knockout_payload = json.loads(KNOCKOUT_SOURCE.read_text(encoding="utf-8"))

    window_ids = {record["match_id"] for record in windows_payload["windows"]}
    knockout_ids = {record["match_id"] for record in knockout_payload["matches"]}

    assert len(knockout_ids) == 31
    assert window_ids == knockout_ids


def test_source_windows_have_expected_completed_and_future_counts() -> None:
    payload = json.loads(MATCH_WINDOWS_SOURCE.read_text(encoding="utf-8"))
    statuses = [record["window_status"] for record in payload["windows"]]

    assert statuses.count("complete") == 24
    assert statuses.count("kickoff_only") == 7
    assert statuses.count("unavailable") == 0
    assert payload["metadata"]["window_status_counts"] == {
        "complete": 24,
        "kickoff_only": 7,
        "unavailable": 0,
    }


def test_completed_source_windows_have_trusted_boundaries() -> None:
    payload = json.loads(MATCH_WINDOWS_SOURCE.read_text(encoding="utf-8"))
    completed = [
        parse_match_window_record(record)
        for record in payload["windows"]
        if record["window_status"] == "complete"
    ]

    assert completed
    for window in completed:
        assert window["kickoff_time"] is not None
        assert window["match_end_time"] is not None
        assert window["match_end_time"] > window["kickoff_time"]
        assert str(window["kickoff_time"].tzinfo) == "UTC"
        assert str(window["match_end_time"].tzinfo) == "UTC"


def test_round_of_16_source_window_is_complete_after_fifa_timeline_enrichment() -> None:
    window = get_match_window("r16_01")

    assert window is not None
    assert window["window_status"] == "complete"
    assert window["fifa_match_id"] == "400021530"
    assert window["kickoff_time"] == pd.Timestamp("2026-07-04T17:00:00Z")
    assert window["match_end_time"] == pd.Timestamp("2026-07-04T19:03:49.161Z")
