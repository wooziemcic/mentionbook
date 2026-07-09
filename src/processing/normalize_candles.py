from __future__ import annotations

from typing import Any

import pandas as pd


class CandleNormalizationError(ValueError):
    """Raised when raw candle records cannot be normalized deterministically."""


CANDLE_COLUMNS = [
    "market_ticker",
    "timestamp",
    "yes_price",
    "price_source",
    "trade_open",
    "trade_high",
    "trade_low",
    "trade_close",
    "trade_mean",
    "trade_previous",
    "yes_bid_open",
    "yes_bid_high",
    "yes_bid_low",
    "yes_bid_close",
    "yes_ask_open",
    "yes_ask_high",
    "yes_ask_low",
    "yes_ask_close",
    "volume",
    "open_interest",
]


def _to_number(value: Any) -> float | None:
    if value in (None, ""):
        return None
    number = pd.to_numeric(value, errors="coerce")
    if pd.isna(number):
        return None
    return float(number)


def _nested_number(candle: dict[str, Any], object_key: str, field_key: str) -> float | None:
    value = candle.get(object_key)
    if not isinstance(value, dict):
        return None
    return _to_number(value.get(field_key))


def _yes_price(candle: dict[str, Any]) -> tuple[float | None, str]:
    trade_close = _nested_number(candle, "price", "close_dollars")
    if trade_close is not None:
        return trade_close, "trade_close"

    bid_close = _nested_number(candle, "yes_bid", "close_dollars")
    ask_close = _nested_number(candle, "yes_ask", "close_dollars")
    if bid_close is not None and ask_close is not None:
        return (bid_close + ask_close) / 2, "bid_ask_midpoint"

    previous_trade = _nested_number(candle, "price", "previous_dollars")
    if previous_trade is not None:
        return previous_trade, "previous_trade"

    return None, "unavailable"


def _iter_candle_sets(raw_candles: Any) -> list[dict[str, Any]]:
    if isinstance(raw_candles, dict):
        if "market_candles" in raw_candles:
            return list(raw_candles["market_candles"])
        if "markets" in raw_candles:
            return list(raw_candles["markets"])
        if "market_ticker" in raw_candles and "candlesticks" in raw_candles:
            return [raw_candles]
    if isinstance(raw_candles, list):
        return raw_candles
    raise CandleNormalizationError("Unsupported raw candle payload shape")


def normalize_candles(raw_candles: Any) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []

    for candle_set in _iter_candle_sets(raw_candles):
        market_ticker = candle_set.get("market_ticker") or candle_set.get("ticker")
        if not market_ticker:
            raise CandleNormalizationError("Candle set is missing market_ticker")

        for candle in candle_set.get("candlesticks", []):
            timestamp = pd.to_datetime(
                candle.get("end_period_ts"), unit="s", utc=True, errors="coerce"
            )
            yes_price, price_source = _yes_price(candle)
            rows.append(
                {
                    "market_ticker": market_ticker,
                    "timestamp": timestamp,
                    "yes_price": yes_price,
                    "price_source": price_source,
                    "trade_open": _nested_number(candle, "price", "open_dollars"),
                    "trade_high": _nested_number(candle, "price", "high_dollars"),
                    "trade_low": _nested_number(candle, "price", "low_dollars"),
                    "trade_close": _nested_number(candle, "price", "close_dollars"),
                    "trade_mean": _nested_number(candle, "price", "mean_dollars"),
                    "trade_previous": _nested_number(
                        candle, "price", "previous_dollars"
                    ),
                    "yes_bid_open": _nested_number(candle, "yes_bid", "open_dollars"),
                    "yes_bid_high": _nested_number(candle, "yes_bid", "high_dollars"),
                    "yes_bid_low": _nested_number(candle, "yes_bid", "low_dollars"),
                    "yes_bid_close": _nested_number(
                        candle, "yes_bid", "close_dollars"
                    ),
                    "yes_ask_open": _nested_number(candle, "yes_ask", "open_dollars"),
                    "yes_ask_high": _nested_number(candle, "yes_ask", "high_dollars"),
                    "yes_ask_low": _nested_number(candle, "yes_ask", "low_dollars"),
                    "yes_ask_close": _nested_number(
                        candle, "yes_ask", "close_dollars"
                    ),
                    "volume": _to_number(candle.get("volume_fp")),
                    "open_interest": _to_number(candle.get("open_interest_fp")),
                }
            )

    df = pd.DataFrame(rows, columns=CANDLE_COLUMNS)
    if df.empty:
        return df

    df = df.drop_duplicates()
    conflicting = df.duplicated(["market_ticker", "timestamp"], keep=False)
    if conflicting.any():
        examples = (
            df.loc[conflicting, ["market_ticker", "timestamp"]]
            .drop_duplicates()
            .head(5)
            .to_dict("records")
        )
        raise CandleNormalizationError(
            f"Conflicting duplicate market_ticker + timestamp rows: {examples}"
        )

    return df.sort_values(["market_ticker", "timestamp"]).reset_index(drop=True)


def save_candles_parquet(candles_df: pd.DataFrame, path: str) -> None:
    candles_df.to_parquet(path, index=False)
