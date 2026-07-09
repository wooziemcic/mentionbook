from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.ui.cards import readable_source
from src.ui.match_windows import is_complete_match_window
from src.utils.datetime_utils import format_new_york_datetime, to_new_york_time


def _add_timeline_marker(
    fig: go.Figure,
    *,
    x_value: object,
    label: str,
    line_color: str,
) -> None:
    fig.add_shape(
        type="line",
        xref="x",
        yref="paper",
        x0=x_value,
        x1=x_value,
        y0=0,
        y1=1,
        line=dict(color=line_color, width=1, dash="dot"),
    )
    fig.add_annotation(
        x=x_value,
        y=1,
        xref="x",
        yref="paper",
        text=label,
        showarrow=False,
        yshift=10,
        font=dict(color="#A9B7C6", size=10),
        align="center",
    )


def yes_probability_timeline(
    candles_df: pd.DataFrame,
    title: str | None = None,
    match_window: dict | None = None,
) -> go.Figure:
    df = candles_df.sort_values("timestamp").copy()
    df["display_timestamp"] = df["timestamp"].map(to_new_york_time)
    df["display_timestamp_text"] = df["timestamp"].map(
        lambda value: format_new_york_datetime(value, include_seconds=True)
    )
    df["yes_probability_pct"] = df["yes_price"] * 100
    df["source_label"] = df["price_source"].map(readable_source)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["display_timestamp"],
            y=df["yes_probability_pct"],
            mode="lines",
            name="Market probability",
            line=dict(color="#71d4bd", width=2),
            customdata=df[
                [
                    "source_label",
                    "display_timestamp_text",
                    "yes_bid_close",
                    "yes_ask_close",
                    "volume",
                    "open_interest",
                ]
            ],
            hovertemplate=(
                "%{customdata[1]}<br>"
                "YES probability: %{y:.1f}%<br>"
                "Source: %{customdata[0]}<br>"
                "YES bid: %{customdata[2]:.1%}<br>"
                "YES ask: %{customdata[3]:.1%}<br>"
                "Candle volume: %{customdata[4]:,.2f}<br>"
                "Open interest: %{customdata[5]:,.2f}<extra></extra>"
            ),
        )
    )

    trades = df[df["price_source"] == "trade_close"]
    if not trades.empty:
        fig.add_trace(
            go.Scatter(
                x=trades["display_timestamp"],
                y=trades["yes_probability_pct"],
                mode="markers",
                name="Trade close observation",
                marker=dict(color="#f0c95a", size=5, line=dict(width=0)),
                customdata=trades[
                    ["source_label", "display_timestamp_text", "volume", "open_interest"]
                ],
                hovertemplate=(
                    "%{customdata[1]}<br>"
                    "Trade-observed YES: %{y:.1f}%<br>"
                    "Source: %{customdata[0]}<br>"
                    "Candle volume: %{customdata[2]:,.2f}<br>"
                    "Open interest: %{customdata[3]:,.2f}<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title=title,
        template="plotly_dark",
        paper_bgcolor="#05080D",
        plot_bgcolor="#080D13",
        margin=dict(l=26, r=18, t=48 if title else 18, b=28),
        height=590,
        hovermode="x unified",
        showlegend=False,
        font=dict(color="#F4F8FB"),
    )
    fig.update_yaxes(
        title="YES probability",
        range=[0, 100],
        ticksuffix="%",
        gridcolor="rgba(255,255,255,0.08)",
        zeroline=False,
    )
    fig.update_xaxes(title="New York time", gridcolor="rgba(255,255,255,0.05)")
    if is_complete_match_window(match_window):
        kickoff_display = to_new_york_time(match_window["kickoff_time"])
        end_display = to_new_york_time(match_window["match_end_time"])
        _add_timeline_marker(
            fig,
            x_value=kickoff_display,
            label="MATCH KICKOFF",
            line_color="rgba(126, 243, 197, 0.70)",
        )
        _add_timeline_marker(
            fig,
            x_value=end_display,
            label="MATCH END",
            line_color="rgba(169, 183, 198, 0.58)",
        )
    return fig
