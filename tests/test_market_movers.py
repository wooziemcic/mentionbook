from __future__ import annotations

import pandas as pd

from src.analytics.market_movers import (
    biggest_negative_movers,
    biggest_positive_movers,
    most_volatile_markets,
)


def analytics_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "market_ticker": "A",
                "mention_label": "Alpha",
                "probability_point_change": 0.30,
                "absolute_probability_point_change": 0.30,
                "probability_range": 0.40,
            },
            {
                "market_ticker": "B",
                "mention_label": "Beta",
                "probability_point_change": -0.20,
                "absolute_probability_point_change": 0.20,
                "probability_range": 0.80,
            },
            {
                "market_ticker": "C",
                "mention_label": "Gamma",
                "probability_point_change": 0.10,
                "absolute_probability_point_change": 0.10,
                "probability_range": 0.20,
            },
        ]
    )


def test_positive_mover_ranking_works() -> None:
    ranked = biggest_positive_movers(analytics_df(), top_n=2)

    assert list(ranked["market_ticker"]) == ["A", "C"]


def test_negative_mover_ranking_works() -> None:
    ranked = biggest_negative_movers(analytics_df(), top_n=2)

    assert list(ranked["market_ticker"]) == ["B", "C"]


def test_volatility_ranking_uses_probability_range() -> None:
    ranked = most_volatile_markets(analytics_df(), top_n=2)

    assert list(ranked["market_ticker"]) == ["B", "A"]
