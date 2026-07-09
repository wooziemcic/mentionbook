from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from src.analytics.replay import (
    get_event_market_state_at_timestamp,
    get_event_replay_window,
)
from src.live.market_state import classify_snapshot_freshness, event_supports_live_state
from src.ui.cards import (
    ROUND_LABELS,
    apply_global_styles,
    fmt_pp,
    fmt_probability,
    match_title,
    readable_profile,
    readable_source,
)
from src.ui.charts import yes_probability_timeline
from src.ui.data import (
    get_match,
    get_market,
    load_event_candles,
    load_market_candles,
    load_market_metrics,
    load_markets,
)
from src.ui.layout import page_eyebrow, section_title, shell_nav, summary_strip
from src.ui.live_data import clear_live_caches, load_live_market_state
from src.ui.match_windows import (
    FULL_HISTORY_VIEW,
    MATCH_VIEW,
    available_timeline_views,
    default_timeline_view,
    filter_candles_for_timeline_view,
    get_match_window,
    is_complete_match_window,
)
from src.ui.navigation import nav_button
from src.ui.pitch import render_match_replay_pitch
from src.ui.provenance import render_market_provenance
from src.ui.tables import observed_moves_table, replay_state_table
from src.ui.theme import render_html
from src.utils.datetime_utils import (
    format_new_york_datetime,
    humanize_seconds,
    to_new_york_time,
)


st.set_page_config(page_title="Mention Detail | MentionBook", layout="wide")
apply_global_styles()


def query_value(key: str) -> str | None:
    value = st.query_params.get(key)
    if isinstance(value, list):
        return value[0] if value else None
    return value


market_ticker = st.session_state.get("market_ticker") or query_value("market_ticker")
if not market_ticker:
    shell_nav(breadcrumb="<strong>Tournament</strong> / Mention")
    nav_button("<- Back to Tournament", "pages/1_Tournament.py", key="missing_mention_back_tournament")
    st.title("Mention Detail")
    st.info("Select a mention market from Match Explorer to view its timeline.")
    st.stop()

market = get_market(market_ticker)
if market is None:
    shell_nav(breadcrumb="<strong>Tournament</strong> / Mention")
    nav_button("<- Back to Tournament", "pages/1_Tournament.py", key="missing_market_back_tournament")
    st.title("Mention Detail")
    st.error("The selected mention market was not found in local analytics data.")
    st.stop()

st.session_state["market_ticker"] = market_ticker
st.query_params["market_ticker"] = market_ticker

match = get_match(event_ticker=market["event_ticker"])
if match is not None:
    st.session_state["match_id"] = match["match_id"]
    st.session_state["event_ticker"] = match["kalshi_event_ticker"]

candles = load_market_candles(market_ticker)
all_metrics = load_market_metrics()
event_metrics = all_metrics[all_metrics["event_ticker"] == market["event_ticker"]]
match_window = get_match_window(match["match_id"]) if match is not None else None

live_state = None
live_error = None
if event_supports_live_state(event_metrics):
    try:
        live_state = load_live_market_state(market_ticker)
    except Exception as exc:
        live_error = exc

mention_label = str(market["mention_label"])
match_label = match_title(match) if match is not None else str(market["event_ticker"])
breadcrumb = f"<strong>Tournament</strong> / {escape(match_label)} / {escape(mention_label)}"
shell_nav(breadcrumb=breadcrumb)
if match is not None:
    nav_button(
        "<- Back to Match",
        "pages/2_Match_Explorer.py",
        key="mention_back_match_top",
        state={
            "match_id": match["match_id"],
            "event_ticker": match["kalshi_event_ticker"],
        },
        query_params={
            "match_id": match["match_id"],
            "event_ticker": match["kalshi_event_ticker"],
        },
    )
else:
    nav_button("<- Back to Tournament", "pages/1_Tournament.py", key="mention_back_tournament_top")

page_eyebrow("Mention Market")
render_html(
    f"""
    <div class="mb-title-xl mb-mention-title" style="font-size:clamp(3rem,6vw,6.5rem);">{escape(mention_label)}</div>
    <div class="mb-copy">Will the announcers say "{escape(mention_label)}"?</div>
    """
)
if match is not None:
    render_html(
        f"<div class='mb-meta'>{escape(ROUND_LABELS.get(match['round'], match['round']))} &middot; {escape(match_label)} &middot; <span class='mb-mono'>{escape(market_ticker)}</span></div>",
    )
else:
    render_html(f"<div class='mb-meta'><span class='mb-mono'>{escape(market_ticker)}</span></div>")

current_probability = market.get("closing_probability")
current_source = market.get("closing_price_source")
current_caption = "Historical latest"
freshness = None
if live_state is not None:
    current_probability = live_state.get("current_yes_probability")
    current_source = live_state.get("current_probability_source")
    freshness = classify_snapshot_freshness(live_state.get("fetched_at"))
    current_caption = f"Live snapshot - {freshness['freshness'].title()}"

difference = (
    current_probability - market.get("opening_probability")
    if current_probability is not None and pd.notna(market.get("opening_probability"))
    else None
)
latest_difference = (
    current_probability - market.get("closing_probability")
    if live_state is not None
    and current_probability is not None
    and pd.notna(market.get("closing_probability"))
    else None
)

render_html(
    f"""
    <div class="mb-panel" style="margin:1.25rem 0 1rem;">
      <div class="mb-eyebrow">{escape(current_caption)}</div>
      <div style="display:flex;align-items:end;justify-content:space-between;gap:1.2rem;flex-wrap:wrap;">
        <div>
          <div style="font-size:5rem;line-height:0.9;font-weight:920;color:var(--mb-text);">{fmt_probability(current_probability)}</div>
          <div class="mb-meta">CURRENT YES - {escape(readable_source(current_source))}</div>
        </div>
        <div style="text-align:right;">
          <div class="{ 'mb-up' if difference is not None and difference >= 0 else 'mb-down' }" style="font-size:1.65rem;font-weight:880;">{fmt_pp(difference)}</div>
          <div class="mb-meta">since first observed</div>
        </div>
      </div>
    </div>
    """
)

if live_error is not None:
    st.warning(
        "Live Kalshi data unavailable. Showing the latest local snapshot. "
        f"Details: {live_error}"
    )
elif live_state is not None:
    left, right = st.columns([1, 1])
    with left:
        st.caption(
            f"Live snapshot fetched {humanize_seconds(freshness['data_age_seconds'])} ago. "
            f"Kalshi updated {format_new_york_datetime(live_state.get('updated_time'), include_seconds=True)}."
        )
    with right:
        st.caption(f"Difference from historical latest: {fmt_pp(latest_difference)}")
    if st.button("Refresh live data"):
        clear_live_caches()

summary_strip(
    [
        ("FIRST OBSERVED", fmt_probability(market.get("opening_probability")), readable_source(market.get("opening_price_source"))),
        ("PEAK", fmt_probability(market.get("peak_probability")), None),
        ("LOW", fmt_probability(market.get("minimum_probability")), None),
        ("NET MOVE", fmt_pp(market.get("probability_point_change")), None),
        ("PROFILE", readable_profile(market.get("price_observation_profile")).upper(), None),
    ]
)

timeline_views = available_timeline_views(match_window)
view_key = f"timeline_view_{market_ticker}"
if view_key not in st.session_state or st.session_state[view_key] not in timeline_views:
    st.session_state[view_key] = default_timeline_view(match_window)

if is_complete_match_window(match_window):
    cols = st.columns([0.13, 0.18, 0.69])
    with cols[0]:
        if st.button("MATCH", key=f"{view_key}_match"):
            st.session_state[view_key] = MATCH_VIEW
    with cols[1]:
        if st.button("FULL HISTORY", key=f"{view_key}_full"):
            st.session_state[view_key] = FULL_HISTORY_VIEW
else:
    st.session_state[view_key] = FULL_HISTORY_VIEW

timeline_view = st.session_state[view_key]
chart_candles = filter_candles_for_timeline_view(candles, match_window, timeline_view)
chart_is_match_only = timeline_view == MATCH_VIEW and is_complete_match_window(match_window)

section_title("Match Market Timeline" if chart_is_match_only else "YES Probability Timeline")
if chart_is_match_only:
    st.caption(
        "YES probability from kickoff through match conclusion. Chart window: Match only. "
        "Summary metrics remain full-history analytics."
    )
else:
    st.caption("Line: market probability. Dots: observed trade closes. X-axis is New York local time.")
st.plotly_chart(
    yes_probability_timeline(chart_candles, match_window=match_window if chart_is_match_only else None),
    use_container_width=True,
)

section_title("Match Replay Pitch")
render_match_replay_pitch(
    market_ticker=market_ticker,
    mention_label=mention_label,
    match_window=match_window,
    candles_df=candles,
    timeline_view=timeline_view,
)

section_title("Observed Moves")
cols = st.columns(2)
with cols[0]:
    st.markdown("**LARGEST UP MOVES**")
    st.dataframe(
        observed_moves_table(candles, positive=True, top_n=5),
        hide_index=True,
        use_container_width=True,
    )
with cols[1]:
    st.markdown("**LARGEST DOWN MOVES**")
    st.dataframe(
        observed_moves_table(candles, positive=False, top_n=5),
        hide_index=True,
        use_container_width=True,
    )
st.caption("Observed moves compare consecutive valid probability observations; they are not one-minute moves unless the timestamps are exactly one minute apart.")

section_title("Market Replay")
st.caption("Advanced replay uses the latest known candle at or before the selected timestamp.")
if st.checkbox("Load replay state for this match"):
    if match is None:
        st.warning("Replay state requires a mapped match.")
    else:
        tickers = tuple(event_metrics["market_ticker"].tolist())
        event_candles = load_event_candles(tickers)
        markets_df = load_markets()
        window = get_event_replay_window(markets_df, event_candles, market["event_ticker"])
        if window["first_timestamp"] is None:
            st.info("No replay window is available for this match.")
        else:
            min_dt = to_new_york_time(window["first_timestamp"]).to_pydatetime()
            max_dt = to_new_york_time(window["last_timestamp"]).to_pydatetime()
            selected_dt = st.slider(
                "Replay timestamp",
                min_value=min_dt,
                max_value=max_dt,
                value=max_dt,
                format="YYYY-MM-DD HH:mm",
            )
            state = get_event_market_state_at_timestamp(
                markets_df,
                event_candles,
                market["event_ticker"],
                selected_dt,
            )
            st.dataframe(
                replay_state_table(state),
                hide_index=True,
                use_container_width=True,
            )

render_market_provenance(
    market_ticker=market_ticker,
    historical_timestamp=market.get("last_timestamp"),
    historical_price_source=market.get("closing_price_source"),
    live_state=live_state,
)

if match is not None:
    nav_button(
        "<- Back to Match",
        "pages/2_Match_Explorer.py",
        key="mention_back_match_bottom",
        state={
            "match_id": match["match_id"],
            "event_ticker": match["kalshi_event_ticker"],
        },
        query_params={
            "match_id": match["match_id"],
            "event_ticker": match["kalshi_event_ticker"],
        },
    )
else:
    nav_button("<- Back to Tournament", "pages/1_Tournament.py", key="mention_back_tournament_bottom")
