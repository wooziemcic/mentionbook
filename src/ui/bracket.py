from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from src.ui.cards import ROUND_LABELS, fmt_datetime, fmt_probability, match_score, match_title
from src.ui.theme import render_html


ROUND_ORDER = ["r32", "r16", "qf", "sf", "f"]
ROUND_SHORT = {"r32": "R32", "r16": "R16", "qf": "QF", "sf": "SF", "f": "FINAL"}
TEAM_CODES = {
    "United States": "USA",
    "South Africa": "RSA",
    "DR Congo": "COD",
    "Bosnia and Herzegovina": "BIH",
    "Cape Verde": "CPV",
}


def round_selector(default_round: str = "qf") -> str:
    current = default_round if default_round in ROUND_ORDER else "qf"
    columns = st.columns(len(ROUND_ORDER))
    for index, round_id in enumerate(ROUND_ORDER):
        label = ROUND_SHORT[round_id]
        active_label = f"{label} *" if round_id == current else label
        if columns[index].button(active_label, key=f"stage_{round_id}", use_container_width=True):
            current = round_id
    return current


def round_date_range(matches_df: pd.DataFrame) -> str:
    dates = pd.to_datetime(matches_df["scheduled_time"], errors="coerce").dropna()
    if dates.empty:
        return "Dates TBD"
    start = dates.min()
    end = dates.max()
    if start.date() == end.date():
        return fmt_datetime(start, date_only=True)
    return f"{start.strftime('%b %d')} - {end.strftime('%b %d')}"


def match_market_counts(markets_df: pd.DataFrame) -> pd.Series:
    return markets_df.groupby("event_ticker")["market_ticker"].nunique()


def display_status(row: pd.Series) -> str:
    if str(row.get("team_1", "")).upper() == "TBD" or str(row.get("team_2", "")).upper() == "TBD":
        return "TBD"
    if row.get("winner"):
        return "Completed"
    return "Scheduled"


def team_code(team_name: str | None) -> str:
    if not team_name or str(team_name).upper() == "TBD":
        return "TBD"
    name = str(team_name)
    if name in TEAM_CODES:
        return TEAM_CODES[name]
    return "".join(part[0] for part in name.split()[:3]).upper() if len(name.split()) > 1 else name[:3].upper()


def _pulse_rows(pulse_df: pd.DataFrame) -> str:
    rows = []
    for _, row in pulse_df.head(2).iterrows():
        rows.append(
            f"""
            <div class="mb-terminal-row" style="grid-template-columns:minmax(0,1fr) 58px;">
              <div class="mb-terminal-name">{escape(str(row.get('mention_label', '-')))}</div>
              <div class="mb-terminal-num">{fmt_probability(row.get('closing_probability'))}</div>
            </div>
            """
        )
    return "".join(rows) if rows else "<div class='mb-meta'>No pulse yet</div>"


def render_match_card(row: pd.Series, mention_count: int, pulse_df: pd.DataFrame) -> bool:
    mapped = bool(row.get("kalshi_event_ticker")) and row.get("mapping_status") == "mapped"
    score = match_score(row)
    status = display_status(row)
    date = fmt_datetime(row.get("scheduled_time"), date_only=True)
    match_id = str(row.get("match_id"))
    team_1 = str(row.get("team_1") or "TBD")
    team_2 = str(row.get("team_2") or "TBD")
    inactive = "" if mapped else " inactive"
    score_html = f"<div class='mb-meta'>{escape(score)}</div>" if score else ""

    render_html(
        f"""
        <div class="mb-match-card{inactive}">
          <div>
            <div class="mb-match-code">{escape(ROUND_SHORT.get(row.get('round'), str(row.get('round')).upper()))} {escape(match_id.split('_')[-1].upper())}</div>
            <div class="mb-team-grid">
              <div class="mb-team-code">{escape(team_code(team_1))}</div>
              <div class="mb-team-name">{escape(team_1)}</div>
              <div class="mb-team-code">{escape(team_code(team_2))}</div>
              <div class="mb-team-name">{escape(team_2)}</div>
            </div>
            {score_html}
            <div class="mb-meta">{escape(date.upper())} &middot; {escape(status.upper())}</div>
            <div class="mb-meta" style="margin-top:0.45rem;">{mention_count:,} MARKETS</div>
          </div>
          <div style="margin-top:0.75rem;">
            <div class="mb-eyebrow" style="margin-bottom:0.15rem;">Market Pulse</div>
            {_pulse_rows(pulse_df)}
          </div>
        </div>
        """
    )
    if mapped:
        return st.button("View market ->", key=f"open_{row['match_id']}", use_container_width=True)
    st.button("Unavailable", key=f"disabled_{row['match_id']}", disabled=True, use_container_width=True)
    return False
