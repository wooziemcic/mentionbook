from __future__ import annotations

import streamlit as st

from src.ui.bracket import (
    match_market_counts,
    render_match_card,
    round_date_range,
    round_selector,
)
from src.ui.cards import ROUND_LABELS, apply_global_styles
from src.ui.data import load_knockout_matches, load_market_metrics, load_markets
from src.ui.layout import page_eyebrow, section_title, shell_nav
from src.ui.navigation import nav_button
from src.ui.theme import render_html


st.set_page_config(page_title="Tournament | MentionBook", layout="wide")
apply_global_styles()
shell_nav(context="WORLD CUP 2026", breadcrumb="<strong>Tournament</strong>")
nav_button("<- Home", "app.py", key="back_home_from_tournament")

matches = load_knockout_matches()
markets = load_markets()
metrics = load_market_metrics()
counts = match_market_counts(markets)

page_eyebrow("2026 FIFA World Cup")
st.title("Mention Market Replay")
render_html(
    "<div class='mb-copy'>Follow the knockout bracket through the markets for what announcers might say.</div>",
)

selected_round = round_selector(st.session_state.get("selected_round", "qf"))
st.session_state["selected_round"] = selected_round

round_matches = matches[matches["round"] == selected_round].sort_values(
    ["scheduled_time", "match_id"]
)

section_title(ROUND_LABELS[selected_round].upper())
render_html(
    f"<div class='mb-meta'>{round_date_range(round_matches).upper()}</div>",
)

column_count = 4 if selected_round in {"r32", "r16"} else 2 if selected_round in {"qf", "sf"} else 1
columns = st.columns(column_count)

for index, (_, row) in enumerate(round_matches.iterrows()):
    event_ticker = row.get("kalshi_event_ticker")
    mention_count = int(counts.get(event_ticker, 0)) if event_ticker else 0
    pulse = (
        metrics[metrics["event_ticker"] == event_ticker]
        .sort_values(["closing_probability", "mention_label"], ascending=[False, True])
        .head(2)
        if event_ticker
        else metrics.iloc[0:0]
    )
    with columns[index % column_count]:
        if render_match_card(row, mention_count, pulse):
            st.session_state["match_id"] = row["match_id"]
            st.session_state["event_ticker"] = event_ticker
            st.query_params["match_id"] = row["match_id"]
            st.query_params["event_ticker"] = event_ticker
            st.switch_page("pages/2_Match_Explorer.py")
