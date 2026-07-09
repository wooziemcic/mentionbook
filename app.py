from __future__ import annotations

import streamlit as st

from src.analytics.market_movers import biggest_absolute_movers
from src.ui.cards import apply_global_styles
from src.ui.data import load_knockout_matches, load_market_metrics
from src.ui.layout import data_strip, hero_title, page_eyebrow, section_title, shell_nav, terminal_rows
from src.ui.theme import render_html


st.set_page_config(page_title="MentionBook", layout="wide")
apply_global_styles()
shell_nav()

matches = load_knockout_matches()
metrics = load_market_metrics()

left, right = st.columns([1.35, 0.65], vertical_alignment="bottom")
with left:
    page_eyebrow("MentionBook")
    hero_title("The market for what gets said.")
    render_html(
        """
        <div class="mb-copy">
        World Cup 2026 announcer mention markets, replayed through market probability.
        </div>
        <div class="mb-flow">Tournament -> Match -> Mention -> Market Timeline</div>
        """
    )
    if st.button("Explore tournament ->", type="primary"):
        st.switch_page("pages/1_Tournament.py")

with right:
    section_title("Market Pulse")
    representative = metrics[metrics["event_ticker"] == "KXWCMENTION-26JUL09FRAMAR"]
    pulse = biggest_absolute_movers(representative, top_n=5)
    terminal_rows(pulse, max_rows=5)

data_strip(
    [
        ("Knockout matches", f"{len(matches):,}"),
        ("Mention markets", f"{len(metrics):,}"),
        ("Market observations", f"{int(metrics['observed_candle_count'].sum()) / 1_000_000:.2f}M"),
    ]
)

st.caption(
    "MentionBook is an independent analytics and visualization project. It does not "
    "place trades or provide betting recommendations."
)
