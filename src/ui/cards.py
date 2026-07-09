from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st

from src.ui.theme import apply_theme, render_html
from src.utils.datetime_utils import format_new_york_datetime


PROFILE_LABELS = {
    "trade_rich": "Trade rich",
    "mixed": "Mixed",
    "quote_dominant": "Quote dominant",
    "no_trade_observations": "No trade observations",
}

SOURCE_LABELS = {
    "last_price": "Last price",
    "trade_close": "Trade close",
    "bid_ask_midpoint": "Bid/ask midpoint",
    "previous_trade": "Previous trade",
    "unavailable": "Unavailable",
}

ROUND_LABELS = {
    "r32": "Round of 32",
    "r16": "Round of 16",
    "qf": "Quarterfinals",
    "sf": "Semifinals",
    "f": "Final",
}


def apply_global_styles() -> None:
    apply_theme()


def fmt_probability(value: Any) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):.0%}"


def fmt_probability_precise(value: Any) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):.1%}"


def fmt_pp(value: Any) -> str:
    if value is None or pd.isna(value):
        return "-"
    signed = "+" if float(value) > 0 else ""
    return f"{signed}{float(value) * 100:.0f} pp"


def fmt_pp_precise(value: Any) -> str:
    if value is None or pd.isna(value):
        return "-"
    signed = "+" if float(value) > 0 else ""
    return f"{signed}{float(value) * 100:.1f} pp"


def fmt_datetime(value: Any, date_only: bool = False) -> str:
    return format_new_york_datetime(value, date_only=date_only)


def readable_profile(value: Any) -> str:
    return PROFILE_LABELS.get(str(value), "-")


def readable_source(value: Any) -> str:
    return SOURCE_LABELS.get(str(value), "-")


def metric_tile(label: str, value: str, caption: str | None = None) -> None:
    caption_html = f"<div class='mb-subtle'>{escape(caption)}</div>" if caption else ""
    render_html(
        f"""
        <div class="mb-metric">
          <div class="mb-metric-label">{escape(label)}</div>
          <div class="mb-metric-value">{escape(value)}</div>
          {caption_html}
        </div>
        """
    )


def match_title(row: pd.Series) -> str:
    team_1 = row.get("team_1") or "TBD"
    team_2 = row.get("team_2") or "TBD"
    return f"{team_1} vs {team_2}"


def match_score(row: pd.Series) -> str:
    s1 = row.get("team_1_score")
    s2 = row.get("team_2_score")
    if pd.isna(s1) or pd.isna(s2):
        return ""
    return f"{int(s1)}-{int(s2)}"
