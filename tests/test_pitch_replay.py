from __future__ import annotations

import pandas as pd
import pytest

from src.ui.match_windows import FULL_HISTORY_VIEW, MATCH_VIEW
from src.ui.pitch import (
    format_elapsed_match_time,
    get_market_state_at_match_time,
    kickoff_reference_observation,
    latest_observation_at_or_before,
    replay_pitch_available,
    replay_progress_ratio,
    replay_slider_bounds,
    step_replay_timestamp,
    timestamp_for_replay_minute,
)


def _window(end: str = "2026-07-09T21:45:00Z") -> dict:
    return {
        "match_id": "test",
        "kickoff_time": pd.Timestamp("2026-07-09T20:00:00Z"),
        "match_end_time": pd.Timestamp(end),
        "window_status": "complete",
        "window_source": "fixture",
    }


def _candles(times_and_prices: list[tuple[str, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "market_ticker": ["M1"] * len(times_and_prices),
            "timestamp": [pd.Timestamp(ts) for ts, _price in times_and_prices],
            "yes_price": [price for _ts, price in times_and_prices],
            "price_source": ["trade_close"] * len(times_and_prices),
            "yes_bid_close": [0.1] * len(times_and_prices),
            "yes_ask_close": [0.2] * len(times_and_prices),
            "volume": [1.0] * len(times_and_prices),
            "open_interest": [2.0] * len(times_and_prices),
        }
    )


def test_kickoff_reference_prefers_candle_at_or_before_kickoff() -> None:
    row = kickoff_reference_observation(
        _candles(
            [
                ("2026-07-09T19:59:00Z", 0.4),
                ("2026-07-09T20:01:00Z", 0.8),
            ]
        ),
        _window(),
    )
    assert row is not None
    assert row["yes_price"] == 0.4


def test_kickoff_reference_falls_back_to_first_post_kickoff_candle() -> None:
    row = kickoff_reference_observation(
        _candles(
            [
                ("2026-07-09T20:01:00Z", 0.8),
                ("2026-07-09T20:02:00Z", 0.9),
            ]
        ),
        _window(),
    )
    assert row is not None
    assert row["yes_price"] == 0.8


def test_selected_replay_minute_uses_latest_candle_at_or_before_time() -> None:
    state = get_market_state_at_match_time(
        market_ticker="M1",
        mention_label="Bicycle",
        selected_timestamp=pd.Timestamp("2026-07-09T20:03:00Z"),
        match_window=_window(),
        candles_df=_candles(
            [
                ("2026-07-09T20:01:00Z", 0.3),
                ("2026-07-09T20:04:00Z", 0.9),
            ]
        ),
    )
    assert state["yes_probability"] == 0.3
    assert state["effective_observation_timestamp"] == pd.Timestamp("2026-07-09T20:01:00Z")


def test_future_candle_is_never_used() -> None:
    row = latest_observation_at_or_before(
        _candles([("2026-07-09T20:04:00Z", 0.9)]),
        _window(),
        pd.Timestamp("2026-07-09T20:03:00Z"),
    )
    assert row is None


def test_elapsed_match_time_formatting() -> None:
    assert (
        format_elapsed_match_time(
            pd.Timestamp("2026-07-09T20:00:00Z"),
            pd.Timestamp("2026-07-09T21:07:00Z"),
        )
        == "67:00"
    )


def test_replay_progress_ratio_at_boundaries() -> None:
    window = _window()
    assert replay_progress_ratio(window, pd.Timestamp("2026-07-09T20:00:00Z")) == 0
    assert replay_progress_ratio(window, pd.Timestamp("2026-07-09T21:45:00Z")) == 1


def test_extra_time_match_window_is_fully_supported() -> None:
    window = _window("2026-07-09T22:05:00Z")
    assert replay_slider_bounds(window) == (0, 125)
    assert timestamp_for_replay_minute(window, 124) == pd.Timestamp("2026-07-09T22:04:00Z")
    assert (
        format_elapsed_match_time(
            window["kickoff_time"], timestamp_for_replay_minute(window, 104)
        )
        == "104:00"
    )


def test_replay_pitch_disabled_without_complete_window() -> None:
    assert not replay_pitch_available(None, MATCH_VIEW)
    assert not replay_pitch_available({"window_status": "kickoff_only"}, MATCH_VIEW)


def test_match_mode_enables_replay_pitch_when_complete_window_exists() -> None:
    assert replay_pitch_available(_window(), MATCH_VIEW)


def test_full_history_does_not_claim_match_only_replay_context() -> None:
    assert not replay_pitch_available(_window(), FULL_HISTORY_VIEW)


def test_one_minute_step_logic_increments_and_decrements() -> None:
    window = _window()
    start = pd.Timestamp("2026-07-09T20:10:00Z")
    assert step_replay_timestamp(window, start, minutes=1) == pd.Timestamp(
        "2026-07-09T20:11:00Z"
    )
    assert step_replay_timestamp(window, start, minutes=-1) == pd.Timestamp(
        "2026-07-09T20:09:00Z"
    )


def test_arrow_state_step_clamps_to_window_edges() -> None:
    window = _window()
    assert step_replay_timestamp(window, window["kickoff_time"], minutes=-1) == window["kickoff_time"]
    assert step_replay_timestamp(window, window["match_end_time"], minutes=1) == window["match_end_time"]


def test_kickoff_delta_calculation_is_correct() -> None:
    state = get_market_state_at_match_time(
        market_ticker="M1",
        mention_label="Bicycle",
        selected_timestamp=pd.Timestamp("2026-07-09T20:04:00Z"),
        match_window=_window(),
        candles_df=_candles(
            [
                ("2026-07-09T20:00:00Z", 0.2),
                ("2026-07-09T20:04:00Z", 0.55),
            ]
        ),
    )
    assert state["kickoff_probability"] == 0.2
    assert state["change_since_kickoff"] == pytest.approx(0.35)


def test_selected_ticker_state_is_stable_for_same_inputs() -> None:
    args = {
        "market_ticker": "M1",
        "mention_label": "Bicycle",
        "selected_timestamp": pd.Timestamp("2026-07-09T20:04:00Z"),
        "match_window": _window(),
        "candles_df": _candles([("2026-07-09T20:04:00Z", 0.55)]),
    }
    assert get_market_state_at_match_time(**args) == get_market_state_at_match_time(**args)


def test_no_future_interpolation_occurs() -> None:
    state = get_market_state_at_match_time(
        market_ticker="M1",
        mention_label="Bicycle",
        selected_timestamp=pd.Timestamp("2026-07-09T20:02:00Z"),
        match_window=_window(),
        candles_df=_candles(
            [
                ("2026-07-09T20:01:00Z", 0.25),
                ("2026-07-09T20:03:00Z", 0.75),
            ]
        ),
    )
    assert state["yes_probability"] == 0.25
