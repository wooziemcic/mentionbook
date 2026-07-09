from __future__ import annotations

import pandas as pd

from src.ui.cards import (
    fmt_pp,
    fmt_pp_precise,
    fmt_probability,
    fmt_probability_precise,
    readable_profile,
    readable_source,
)
from src.utils.datetime_utils import format_new_york_datetime


def market_metrics_table(
    metrics_df: pd.DataFrame,
    *,
    live_comparison_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    live_lookup = {}
    if live_comparison_df is not None and not live_comparison_df.empty:
        live_lookup = live_comparison_df.set_index("market_ticker").to_dict("index")

    rows = []
    for _, row in metrics_df.iterrows():
        record = {
            "MENTION": row.get("mention_label"),
            "FIRST": fmt_probability(row.get("opening_probability")),
            "LATEST": fmt_probability(row.get("closing_probability")),
            "MOVE": fmt_pp(row.get("probability_point_change")),
            "PEAK": fmt_probability(row.get("peak_probability")),
            "PROFILE": readable_profile(row.get("price_observation_profile")),
            "RESULT": row.get("result") or "-",
        }
        live_row = live_lookup.get(row.get("market_ticker"))
        if live_row:
            record["CURRENT"] = fmt_probability(live_row.get("live_probability"))
            record["SINCE LOCAL"] = fmt_pp(live_row.get("difference"))
            record["CURRENT SOURCE"] = readable_source(live_row.get("live_probability_source"))
        record["MARKET TICKER"] = row.get("market_ticker")
        rows.append(record)
    return pd.DataFrame(rows)


def style_market_table(table_df: pd.DataFrame):
    def move_color(value: object) -> str:
        text = str(value)
        if text.startswith("+"):
            return "color: #54D987; font-weight: 800;"
        if text.startswith("-"):
            return "color: #FF5E6C; font-weight: 800;"
        return "color: #F4F8FB;"

    styler = table_df.style
    move_columns = [col for col in ["MOVE", "SINCE LOCAL"] if col in table_df.columns]
    if move_columns:
        styler = styler.map(move_color, subset=move_columns)
    if "MENTION" in table_df.columns:
        styler = styler.set_properties(subset=["MENTION"], **{"font-weight": "800"})
    return styler


def movers_table(metrics_df: pd.DataFrame, volatility: bool = False) -> pd.DataFrame:
    rows = []
    for _, row in metrics_df.iterrows():
        if volatility:
            rows.append(
                {
                    "Mention": row.get("mention_label"),
                    "Minimum": fmt_probability(row.get("minimum_probability")),
                    "Peak": fmt_probability(row.get("peak_probability")),
                    "Range": fmt_pp(row.get("probability_range")),
                }
            )
        else:
            rows.append(
                {
                    "Mention": row.get("mention_label"),
                    "First observed": fmt_probability(row.get("opening_probability")),
                    "Latest observed": fmt_probability(row.get("closing_probability")),
                    "Change": fmt_pp(row.get("probability_point_change")),
                }
            )
    return pd.DataFrame(rows)


def observed_moves_table(candles_df: pd.DataFrame, *, positive: bool, top_n: int = 5) -> pd.DataFrame:
    valid = candles_df[candles_df["yes_price"].notna()].sort_values("timestamp").copy()
    if valid.empty:
        return pd.DataFrame(
            columns=["Timestamp", "Previous probability", "Current probability", "Change", "Source"]
        )

    valid["previous_probability"] = valid["yes_price"].shift(1)
    valid["observed_move"] = valid["yes_price"] - valid["previous_probability"]
    moves = valid[valid["observed_move"].notna()].copy()
    moves = moves[moves["observed_move"] > 0] if positive else moves[moves["observed_move"] < 0]
    moves = moves.sort_values(
        ["observed_move", "timestamp"],
        ascending=[not positive, True],
        kind="mergesort",
    ).head(top_n)

    rows = []
    for _, row in moves.iterrows():
        rows.append(
            {
                "Timestamp": format_new_york_datetime(row["timestamp"], include_seconds=True),
                "Previous probability": fmt_probability_precise(row["previous_probability"]),
                "Current probability": fmt_probability_precise(row["yes_price"]),
                "Change": fmt_pp_precise(row["observed_move"]),
                "Source": readable_source(row.get("price_source")),
            }
        )
    return pd.DataFrame(rows)


def replay_state_table(state_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in state_df.iterrows():
        rows.append(
            {
                "Mention": row.get("mention_label"),
                "YES probability": fmt_probability_precise(row.get("yes_price")),
                "Source": readable_source(row.get("price_source")),
            }
        )
    return pd.DataFrame(rows)
