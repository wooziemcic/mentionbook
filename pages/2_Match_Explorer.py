from __future__ import annotations

from html import escape

import streamlit as st

from src.analytics.market_movers import (
    biggest_negative_movers,
    biggest_positive_movers,
    most_volatile_markets,
)
from src.live.market_state import event_supports_live_state
from src.ui.cards import ROUND_LABELS, apply_global_styles, fmt_datetime, match_title, readable_profile
from src.ui.data import get_match, load_market_metrics
from src.ui.layout import data_strip, mover_panel, page_eyebrow, section_title, shell_nav
from src.ui.live_data import (
    clear_live_caches,
    live_local_comparison_for_event,
    live_snapshot_metadata,
    load_live_event_state,
)
from src.ui.match_windows import get_match_window, is_complete_match_window
from src.ui.navigation import nav_button
from src.ui.provenance import render_local_snapshot_note
from src.ui.tables import market_metrics_table, style_market_table
from src.ui.theme import render_html
from src.utils.datetime_utils import format_new_york_datetime, humanize_seconds


st.set_page_config(page_title="Match Explorer | MentionBook", layout="wide")
apply_global_styles()


def query_value(key: str) -> str | None:
    value = st.query_params.get(key)
    if isinstance(value, list):
        return value[0] if value else None
    return value


match_id = st.session_state.get("match_id") or query_value("match_id")
event_ticker = st.session_state.get("event_ticker") or query_value("event_ticker")
match = get_match(match_id=match_id, event_ticker=event_ticker)

if match is None or not match.get("kalshi_event_ticker"):
    shell_nav(breadcrumb="<strong>Tournament</strong> / Match Explorer")
    nav_button("<- Back to Tournament", "pages/1_Tournament.py", key="missing_match_back_tournament")
    st.title("Match Explorer")
    st.info("Select a mapped World Cup knockout match to explore its mention markets.")
    st.stop()

st.session_state["match_id"] = match["match_id"]
st.session_state["event_ticker"] = match["kalshi_event_ticker"]
st.query_params["match_id"] = match["match_id"]
st.query_params["event_ticker"] = match["kalshi_event_ticker"]

metrics = load_market_metrics()
event_metrics = metrics[metrics["event_ticker"] == match["kalshi_event_ticker"]].copy()
event_metrics = event_metrics.sort_values("mention_label")
round_label = ROUND_LABELS.get(match["round"], match["round"])
title = match_title(match)

shell_nav(
    breadcrumb=f"<strong>Tournament</strong> / {escape(round_label)} / {escape(title)}"
)
nav_button("<- Back to Tournament", "pages/1_Tournament.py", key="match_back_tournament")

team_1 = escape(str(match.get("team_1") or "TBD")).upper()
team_2 = escape(str(match.get("team_2") or "TBD")).upper()
page_eyebrow(round_label)
render_html(
    f"""
    <div style="display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:1.2rem;align-items:end;margin-bottom:0.7rem;">
      <div class="mb-title-xl" style="font-size:clamp(2.6rem,6vw,5.7rem);text-align:left;">{team_1}</div>
      <div class="mb-accent" style="font-size:1rem;font-weight:900;margin-bottom:0.55rem;">VS</div>
      <div class="mb-title-xl" style="font-size:clamp(2.6rem,6vw,5.7rem);text-align:right;">{team_2}</div>
    </div>
    <div class="mb-meta">{escape(round_label.upper())} &middot; {escape(fmt_datetime(match.get('scheduled_time'), date_only=True).upper())} &middot; <span class="mb-mono">{escape(str(match['kalshi_event_ticker']))}</span></div>
    """
)
match_window = get_match_window(match["match_id"])
if is_complete_match_window(match_window):
    render_html("<div class='mb-meta mb-accent'>MATCH WINDOW AVAILABLE</div>")
render_local_snapshot_note()

live_comparison = None
live_state = None
live_label = "Historical"
live_age = "-"
if event_supports_live_state(event_metrics):
    try:
        live_state = load_live_event_state(match["kalshi_event_ticker"])
        live_metadata = live_snapshot_metadata(live_state)
        live_comparison, comparison_summary = live_local_comparison_for_event(
            event_metrics, live_state
        )
        live_label = str(live_metadata["freshness"]).title()
        live_age = humanize_seconds(live_metadata["data_age_seconds"])
    except Exception as exc:
        st.warning(
            "Live Kalshi data unavailable. Showing the latest local snapshot. "
            f"Details: {exc}"
        )

top_profile = (
    event_metrics["price_observation_profile"].map(readable_profile).value_counts().index[0]
    if not event_metrics.empty
    else "-"
)
market_count = len(live_state) if live_state is not None else len(event_metrics)
data_strip(
    [
        ("Markets", f"{market_count:,}"),
        ("Reported volume", f"{event_metrics['market_volume'].sum():,.0f}"),
        ("Observation profile", top_profile),
    ]
)

if live_state is not None:
    render_html(
        f"""
        <div class="mb-panel">
          <div class="mb-eyebrow">Live Snapshot</div>
          <div class="mb-meta">{escape(live_label)} &middot; fetched {escape(live_age)} ago &middot; Kalshi public REST API</div>
        </div>
        """
    )
    if st.button("Refresh live data"):
        clear_live_caches()

section_title("Market Movers")
cols = st.columns(3)
with cols[0]:
    mover_panel("UP", biggest_positive_movers(event_metrics, top_n=5))
with cols[1]:
    mover_panel("DOWN", biggest_negative_movers(event_metrics, top_n=5))
with cols[2]:
    mover_panel("VOLATILE", most_volatile_markets(event_metrics, top_n=5), volatility=True)

section_title("All Mentions")
search = st.text_input("Search mentions", placeholder="Search mention markets")
filtered = event_metrics
if search:
    filtered = filtered[
        filtered["mention_label"].str.contains(search, case=False, na=False)
    ]

st.dataframe(
    style_market_table(market_metrics_table(filtered, live_comparison_df=live_comparison)),
    hide_index=True,
    use_container_width=True,
    height=460,
)
st.caption(
    "MOVE is shown in percentage points. Current values, when present, are live snapshots and do not alter historical metrics."
)

section_title("Open Mention Timeline")
if event_metrics.empty:
    st.warning("No mention markets are available for this match.")
else:
    options = event_metrics["mention_label"].tolist()
    selected_label = st.selectbox("Mention market", options)
    selected = event_metrics[event_metrics["mention_label"] == selected_label].iloc[0]
    if st.button("Open timeline ->", type="primary"):
        st.session_state["market_ticker"] = selected["market_ticker"]
        st.query_params["market_ticker"] = selected["market_ticker"]
        st.switch_page("pages/3_Mention_Detail.py")
