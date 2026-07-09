from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st

from src.ui.cards import fmt_pp, fmt_probability, readable_profile
from src.ui.theme import render_html


def shell_nav(context: str = "WORLD CUP 2026", breadcrumb: str | None = None) -> None:
    left, right = st.columns([1, 1], vertical_alignment="bottom")
    with left:
        if st.button("MENTIONBOOK", key="mb_wordmark_home"):
            st.switch_page("app.py")
        if breadcrumb:
            render_html(f"<div class='mb-breadcrumb'>{breadcrumb}</div>")
    with right:
        render_html(f"<div class='mb-context' style='text-align:right;'>{escape(context)}</div>")
    render_html("<div class='mb-shell-rule'></div>")


def page_eyebrow(text: str) -> None:
    render_html(f"<div class='mb-eyebrow'>{escape(text)}</div>")


def hero_title(text: str) -> None:
    render_html(f"<div class='mb-title-xl'>{escape(text)}</div>")


def section_title(text: str) -> None:
    render_html(f"<div class='mb-section-title'>{escape(text)}</div>")


def data_strip(items: list[tuple[str, str]]) -> None:
    cells = "".join(
        f"""
        <div class="mb-strip-item">
          <div class="mb-strip-value">{escape(value)}</div>
          <div class="mb-strip-label">{escape(label)}</div>
        </div>
        """
        for label, value in items
    )
    render_html(f"<div class='mb-strip'>{cells}</div>")


def summary_strip(items: list[tuple[str, str, str | None]]) -> None:
    cells = "".join(
        f"""
        <div class="mb-strip-item">
          <div class="mb-strip-label">{escape(label)}</div>
          <div class="mb-strip-value">{escape(value)}</div>
          <div class="mb-meta">{escape(caption or "")}</div>
        </div>
        """
        for label, value, caption in items
    )
    render_html(f"<div class='mb-summary-strip'>{cells}</div>")


def movement_class(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return "mb-up" if float(value) >= 0 else "mb-down"


def terminal_rows(
    rows: pd.DataFrame,
    *,
    name_col: str = "mention_label",
    value_col: str = "closing_probability",
    move_col: str = "probability_point_change",
    max_rows: int = 5,
) -> None:
    if rows.empty:
        render_html("<div class='mb-meta'>No rows available.</div>")
        return
    html_rows = []
    for _, row in rows.head(max_rows).iterrows():
        move = row.get(move_col)
        html_rows.append(
            f"""
            <div class="mb-terminal-row">
              <div class="mb-terminal-name">{escape(str(row.get(name_col, '-')))}</div>
              <div class="mb-terminal-num">{fmt_probability(row.get(value_col))}</div>
              <div class="mb-terminal-num {movement_class(move)}">{fmt_pp(move)}</div>
            </div>
            """
        )
    render_html("<div class='mb-panel'>" + "".join(html_rows) + "</div>")


def mover_panel(title: str, rows: pd.DataFrame, *, volatility: bool = False) -> None:
    body = [f"<div class='mb-panel'><div class='mb-eyebrow'>{escape(title)}</div>"]
    if rows.empty:
        body.append("<div class='mb-meta'>No movers.</div></div>")
        render_html("".join(body))
        return
    for _, row in rows.head(5).iterrows():
        if volatility:
            value = fmt_pp(row.get("probability_range"))
            sub = f"{fmt_probability(row.get('minimum_probability'))} to {fmt_probability(row.get('peak_probability'))}"
            cls = "mb-accent"
        else:
            value = fmt_pp(row.get("probability_point_change"))
            sub = f"{fmt_probability(row.get('opening_probability'))} to {fmt_probability(row.get('closing_probability'))}"
            cls = movement_class(row.get("probability_point_change"))
        body.append(
            f"""
            <div class="mb-terminal-row">
              <div>
                <div class="mb-terminal-name">{escape(str(row.get('mention_label', '-')))}</div>
                <div class="mb-meta">{escape(sub)}</div>
              </div>
              <div></div>
              <div class="mb-terminal-num {cls}">{escape(value)}</div>
            </div>
            """
        )
    body.append("</div>")
    render_html("".join(body))


def profile_badge(profile: Any) -> str:
    return readable_profile(profile).upper()
