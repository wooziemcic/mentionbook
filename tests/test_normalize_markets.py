from __future__ import annotations

import pytest

from src.processing.normalize_markets import MarketNormalizationError, normalize_markets


def test_fixed_point_market_price_strings_convert_correctly() -> None:
    df = normalize_markets(
        [
            {
                "ticker": "M1",
                "event_ticker": "E1",
                "title": "Market",
                "yes_sub_title": "Gillette Stadium",
                "last_price_dollars": "0.8500",
                "yes_bid_dollars": "0.0300",
                "yes_ask_dollars": "0.0400",
                "volume_fp": "123.45",
                "open_interest_fp": "67.89",
            }
        ],
        series_ticker="KXWCMENTION",
    )

    row = df.iloc[0]
    assert row["last_price"] == 0.85
    assert row["yes_bid"] == 0.03
    assert row["yes_ask"] == 0.04
    assert row["volume"] == 123.45
    assert row["open_interest"] == 67.89


def test_mention_label_prefers_yes_sub_title() -> None:
    df = normalize_markets(
        [
            {
                "ticker": "M1",
                "title": "Market",
                "yes_sub_title": "Preferred label",
                "custom_strike": {"Word": "Fallback word"},
            }
        ]
    )

    assert df.iloc[0]["mention_label"] == "Preferred label"
    assert df.iloc[0]["mention_label_fallback"] == False


def test_mention_label_falls_back_to_custom_strike_word() -> None:
    df = normalize_markets(
        [
            {
                "ticker": "M1",
                "title": "Market",
                "custom_strike": {"Word": "Custom word"},
            }
        ]
    )

    assert df.iloc[0]["mention_label"] == "Custom word"
    assert df.iloc[0]["mention_label_fallback"] == False


def test_conflicting_duplicate_market_tickers_raise_error() -> None:
    with pytest.raises(MarketNormalizationError, match="Conflicting duplicate"):
        normalize_markets(
            [
                {"ticker": "M1", "title": "One"},
                {"ticker": "M1", "title": "Two"},
            ]
        )


def test_identical_duplicate_market_tickers_are_deduplicated() -> None:
    market = {"ticker": "M1", "title": "One"}
    df = normalize_markets([market, dict(market)])

    assert len(df) == 1
