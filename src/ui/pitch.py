from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.ui.cards import fmt_pp, fmt_probability, readable_source
from src.ui.match_windows import FULL_HISTORY_VIEW, MATCH_VIEW, is_complete_match_window
from src.ui.theme import render_html
from src.utils.datetime_utils import format_new_york_datetime, to_utc_timestamp


def format_elapsed_match_time(kickoff_time: Any, selected_timestamp: Any) -> str:
    kickoff = to_utc_timestamp(kickoff_time)
    selected = to_utc_timestamp(selected_timestamp)
    if kickoff is None or selected is None:
        return "--:--"
    total_seconds = max(0, int((selected - kickoff).total_seconds()))
    minutes, seconds = divmod(total_seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"


def replay_progress_ratio(match_window: dict[str, Any], selected_timestamp: Any) -> float:
    if not is_complete_match_window(match_window):
        return 0.0
    kickoff = match_window["kickoff_time"]
    match_end = match_window["match_end_time"]
    selected = to_utc_timestamp(selected_timestamp)
    if selected is None:
        return 0.0
    duration = (match_end - kickoff).total_seconds()
    if duration <= 0:
        return 0.0
    ratio = (selected - kickoff).total_seconds() / duration
    return max(0.0, min(1.0, float(ratio)))


def clamp_to_match_window(match_window: dict[str, Any], timestamp: Any) -> pd.Timestamp:
    selected = to_utc_timestamp(timestamp)
    kickoff = match_window["kickoff_time"]
    match_end = match_window["match_end_time"]
    if selected is None or selected < kickoff:
        return kickoff
    if selected > match_end:
        return match_end
    return selected


def step_replay_timestamp(
    match_window: dict[str, Any],
    current_timestamp: Any,
    *,
    minutes: int,
) -> pd.Timestamp:
    selected = clamp_to_match_window(match_window, current_timestamp)
    return clamp_to_match_window(match_window, selected + pd.Timedelta(minutes=minutes))


def replay_slider_bounds(match_window: dict[str, Any]) -> tuple[int, int]:
    kickoff = match_window["kickoff_time"]
    match_end = match_window["match_end_time"]
    total_minutes = int((match_end - kickoff).total_seconds() // 60)
    return 0, max(0, total_minutes)


def timestamp_for_replay_minute(match_window: dict[str, Any], minute: int) -> pd.Timestamp:
    _min, max_minute = replay_slider_bounds(match_window)
    bounded = max(_min, min(max_minute, int(minute)))
    return match_window["kickoff_time"] + pd.Timedelta(minutes=bounded)


def _match_window_candles(candles_df: pd.DataFrame, match_window: dict[str, Any]) -> pd.DataFrame:
    if candles_df.empty:
        return candles_df.copy()
    timestamps = pd.to_datetime(candles_df["timestamp"], utc=True)
    mask = (timestamps >= match_window["kickoff_time"]) & (
        timestamps <= match_window["match_end_time"]
    )
    return candles_df.loc[mask].sort_values("timestamp").reset_index(drop=True)


def kickoff_reference_observation(
    candles_df: pd.DataFrame, match_window: dict[str, Any]
) -> pd.Series | None:
    if candles_df.empty or not is_complete_match_window(match_window):
        return None
    sorted_df = candles_df.sort_values("timestamp").reset_index(drop=True)
    timestamps = pd.to_datetime(sorted_df["timestamp"], utc=True)
    at_or_before = sorted_df[timestamps <= match_window["kickoff_time"]]
    at_or_before = at_or_before[at_or_before["yes_price"].notna()]
    if not at_or_before.empty:
        return at_or_before.iloc[-1]
    match_candles = _match_window_candles(sorted_df, match_window)
    match_candles = match_candles[match_candles["yes_price"].notna()]
    if not match_candles.empty:
        return match_candles.iloc[0]
    return None


def latest_observation_at_or_before(
    candles_df: pd.DataFrame,
    match_window: dict[str, Any],
    selected_timestamp: Any,
) -> pd.Series | None:
    if candles_df.empty or not is_complete_match_window(match_window):
        return None
    selected = clamp_to_match_window(match_window, selected_timestamp)
    match_candles = _match_window_candles(candles_df, match_window)
    timestamps = pd.to_datetime(match_candles["timestamp"], utc=True)
    eligible = match_candles[(timestamps <= selected) & match_candles["yes_price"].notna()]
    if eligible.empty:
        return None
    return eligible.iloc[-1]


def get_market_state_at_match_time(
    *,
    market_ticker: str,
    mention_label: str,
    selected_timestamp: Any,
    match_window: dict[str, Any],
    candles_df: pd.DataFrame,
) -> dict[str, Any]:
    selected = clamp_to_match_window(match_window, selected_timestamp)
    current = latest_observation_at_or_before(candles_df, match_window, selected)
    kickoff = kickoff_reference_observation(candles_df, match_window)
    current_probability = None if current is None else current.get("yes_price")
    kickoff_probability = None if kickoff is None else kickoff.get("yes_price")
    change = (
        current_probability - kickoff_probability
        if current_probability is not None and kickoff_probability is not None
        else None
    )
    return {
        "market_ticker": market_ticker,
        "mention_label": mention_label,
        "selected_timestamp": selected,
        "effective_observation_timestamp": None
        if current is None
        else current.get("timestamp"),
        "yes_probability": current_probability,
        "price_source": None if current is None else current.get("price_source"),
        "yes_bid_close": None if current is None else current.get("yes_bid_close"),
        "yes_ask_close": None if current is None else current.get("yes_ask_close"),
        "volume": None if current is None else current.get("volume"),
        "open_interest": None if current is None else current.get("open_interest"),
        "kickoff_probability": kickoff_probability,
        "kickoff_observation_timestamp": None
        if kickoff is None
        else kickoff.get("timestamp"),
        "change_since_kickoff": change,
        "elapsed_match_time": format_elapsed_match_time(
            match_window["kickoff_time"], selected
        ),
        "progress_ratio": replay_progress_ratio(match_window, selected),
    }


def replay_pitch_available(match_window: dict[str, Any] | None, timeline_view: str) -> bool:
    return timeline_view == MATCH_VIEW and is_complete_match_window(match_window)


def render_arrow_key_support(previous_label: str, next_label: str) -> None:
    components.html(
        f"""
        <script>
        const previousLabel = {previous_label!r};
        const nextLabel = {next_label!r};
        function clickByText(label) {{
          const buttons = Array.from(window.parent.document.querySelectorAll('button'));
          const target = buttons.find((button) => button.innerText.trim() === label);
          if (target) target.click();
        }}
        window.parent.document.addEventListener('keydown', (event) => {{
          if (event.key === 'ArrowLeft') {{
            event.preventDefault();
            clickByText(previousLabel);
          }}
          if (event.key === 'ArrowRight') {{
            event.preventDefault();
            clickByText(nextLabel);
          }}
        }}, true);
        </script>
        """,
        height=0,
    )


def render_pitch(
    *,
    state: dict[str, Any],
    match_window: dict[str, Any],
) -> None:
    ratio = float(state.get("progress_ratio") or 0.0)
    fill_pct = ratio * 100
    brightness = 0.45 + ratio * 0.45
    saturation = 0.35 + ratio * 0.65
    probability = fmt_probability(state.get("yes_probability"))
    kickoff_probability = fmt_probability(state.get("kickoff_probability"))
    delta = fmt_pp(state.get("change_since_kickoff"))
    delta_value = state.get("change_since_kickoff")
    if delta_value is None or delta_value == 0:
        delta_class = ""
    else:
        delta_class = "mb-up" if delta_value > 0 else "mb-down"
    source = readable_source(state.get("price_source"))
    selected_time = format_new_york_datetime(
        state.get("selected_timestamp"), include_seconds=False
    )
    effective_time = format_new_york_datetime(
        state.get("effective_observation_timestamp"), include_seconds=False
    )
    render_html(
        f"""
        <div class="mb-pitch-panel">
          <div class="mb-pitch">
            <div class="mb-pitch-fill" style="width:{fill_pct:.2f}%; opacity:{brightness:.2f}; filter:saturate({saturation:.2f});"></div>
            <svg viewBox="0 0 100 58" preserveAspectRatio="none" class="mb-pitch-lines" aria-hidden="true">
              <rect x="2" y="2" width="96" height="54" rx="1.5" />
              <line x1="50" y1="2" x2="50" y2="56" />
              <circle cx="50" cy="29" r="8" />
              <rect x="2" y="16" width="15" height="26" />
              <rect x="83" y="16" width="15" height="26" />
              <rect x="2" y="22" width="7" height="14" />
              <rect x="91" y="22" width="7" height="14" />
            </svg>
            <div class="mb-pitch-marker" style="left:{fill_pct:.2f}%"></div>
            <div class="mb-pitch-time">{escape(state['elapsed_match_time'])}</div>
          </div>
          <div class="mb-pitch-readout">
            <div>
              <div class="mb-eyebrow">Market odds / probability</div>
              <div class="mb-pitch-label">{escape(str(state.get('mention_label') or '-'))}</div>
              <div class="mb-meta">{escape(selected_time)} &middot; latest observation {escape(effective_time)}</div>
            </div>
            <div class="mb-pitch-prob">{escape(probability)}</div>
            <div>
              <div class="mb-meta">Kickoff reference</div>
              <div class="mb-terminal-num">{escape(kickoff_probability)}</div>
              <div class="mb-meta">Change since kickoff</div>
              <div class="mb-terminal-num {delta_class}">{escape(delta)}</div>
            </div>
            <div>
              <div class="mb-meta">Source</div>
              <div class="mb-terminal-name">{escape(source)}</div>
              <div class="mb-meta">YES bid / ask</div>
              <div class="mb-terminal-num">{fmt_probability(state.get('yes_bid_close'))} / {fmt_probability(state.get('yes_ask_close'))}</div>
            </div>
          </div>
        </div>
        """
    )


def render_match_replay_pitch(
    *,
    market_ticker: str,
    mention_label: str,
    match_window: dict[str, Any] | None,
    candles_df: pd.DataFrame,
    timeline_view: str,
) -> None:
    if not replay_pitch_available(match_window, timeline_view):
        st.caption(
            "Match replay pitch is available after a completed match window is known and MATCH view is selected."
        )
        return

    key = f"match_replay_minute_{market_ticker}"
    min_minute, max_minute = replay_slider_bounds(match_window)
    if key not in st.session_state:
        st.session_state[key] = min_minute
    st.session_state[key] = max(min_minute, min(max_minute, int(st.session_state[key])))

    prev_label = "-1 MIN"
    next_label = "+1 MIN"
    render_arrow_key_support(prev_label, next_label)

    controls = st.columns([0.12, 0.76, 0.12])
    with controls[0]:
        if st.button(prev_label, key=f"{key}_prev"):
            st.session_state[key] = max(min_minute, int(st.session_state[key]) - 1)
    with controls[1]:
        st.slider(
            "Replay minute",
            min_value=min_minute,
            max_value=max_minute,
            step=1,
            format="%d min",
            key=key,
        )
    with controls[2]:
        if st.button(next_label, key=f"{key}_next"):
            st.session_state[key] = min(max_minute, int(st.session_state[key]) + 1)

    selected_timestamp = timestamp_for_replay_minute(match_window, st.session_state[key])
    state = get_market_state_at_match_time(
        market_ticker=market_ticker,
        mention_label=mention_label,
        selected_timestamp=selected_timestamp,
        match_window=match_window,
        candles_df=candles_df,
    )
    render_pitch(state=state, match_window=match_window)
    st.caption(
        "Replay uses the latest market observation at or before the selected minute. "
        "Arrow keys attempt to move the replay one minute at a time; the visible controls are the reliable fallback."
    )
