from __future__ import annotations

from typing import Any

import pandas as pd


class MarketNormalizationError(ValueError):
    """Raised when raw market records cannot be normalized deterministically."""


PRICE_FIELDS = {
    "last_price": "last_price_dollars",
    "previous_price": "previous_price_dollars",
    "yes_bid": "yes_bid_dollars",
    "yes_ask": "yes_ask_dollars",
    "no_bid": "no_bid_dollars",
    "no_ask": "no_ask_dollars",
    "liquidity": "liquidity_dollars",
}

NUMERIC_FIELDS = {
    "volume": "volume_fp",
    "volume_24h": "volume_24h_fp",
    "open_interest": "open_interest_fp",
}

TIME_FIELDS = [
    "open_time",
    "close_time",
    "created_time",
    "updated_time",
    "expected_expiration_time",
    "expiration_time",
]

MARKET_COLUMNS = [
    "series_ticker",
    "event_ticker",
    "market_ticker",
    "market_title",
    "mention_label",
    "mention_label_fallback",
    "status",
    "open_time",
    "close_time",
    "created_time",
    "updated_time",
    "expected_expiration_time",
    "expiration_time",
    "result",
    "last_price",
    "previous_price",
    "yes_bid",
    "yes_ask",
    "no_bid",
    "no_ask",
    "volume",
    "volume_24h",
    "open_interest",
    "liquidity",
    "can_close_early",
    "early_close_condition",
]


def _to_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    number = pd.to_numeric(value, errors="coerce")
    if pd.isna(number):
        return None
    return float(number)


def _custom_word(market: dict[str, Any]) -> str | None:
    custom_strike = market.get("custom_strike")
    if isinstance(custom_strike, dict):
        word = custom_strike.get("Word")
        if word:
            return str(word)
    return None


def _mention_label(market: dict[str, Any]) -> tuple[str | None, bool]:
    yes_subtitle = market.get("yes_sub_title")
    if yes_subtitle:
        return str(yes_subtitle), False

    custom_word = _custom_word(market)
    if custom_word:
        return custom_word, False

    return market.get("title"), True


def _dedupe_markets(markets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_ticker: dict[str, dict[str, Any]] = {}
    for market in markets:
        ticker = market.get("ticker")
        if not ticker:
            raise MarketNormalizationError("Market record is missing ticker")

        if ticker in by_ticker:
            if market != by_ticker[ticker]:
                raise MarketNormalizationError(
                    f"Conflicting duplicate market ticker: {ticker}"
                )
            continue

        by_ticker[str(ticker)] = market

    return list(by_ticker.values())


def normalize_markets(
    markets: list[dict[str, Any]], *, series_ticker: str | None = None
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    for market in _dedupe_markets(markets):
        mention_label, mention_label_fallback = _mention_label(market)
        row: dict[str, Any] = {
            "series_ticker": series_ticker or market.get("series_ticker"),
            "event_ticker": market.get("event_ticker"),
            "market_ticker": market.get("ticker"),
            "market_title": market.get("title"),
            "mention_label": mention_label,
            "mention_label_fallback": mention_label_fallback,
            "status": market.get("status"),
            "result": market.get("result"),
            "can_close_early": market.get("can_close_early"),
            "early_close_condition": market.get("early_close_condition"),
        }

        for output_field, raw_field in PRICE_FIELDS.items():
            row[output_field] = _to_number(market.get(raw_field))

        for output_field, raw_field in NUMERIC_FIELDS.items():
            row[output_field] = _to_number(market.get(raw_field))

        for time_field in TIME_FIELDS:
            row[time_field] = pd.to_datetime(
                market.get(time_field), utc=True, errors="coerce"
            )

        rows.append(row)

    return pd.DataFrame(rows, columns=MARKET_COLUMNS)


def save_markets_parquet(markets_df: pd.DataFrame, path: str) -> None:
    markets_df.to_parquet(path, index=False)
