from __future__ import annotations

import pandas as pd

from src.analytics.market_movers import ANALYTICS_COLUMNS
from src.processing.normalize_candles import CANDLE_COLUMNS
from src.processing.normalize_markets import MARKET_COLUMNS
from src.sync.analytics_sync import build_metric_rows_for_markets, refresh_market_metrics


def _market(ticker: str, status: str = "active", volume: float = 10.0) -> dict:
    row = {column: None for column in MARKET_COLUMNS}
    row.update(
        {
            "series_ticker": "KXWCMENTION",
            "event_ticker": "EV",
            "market_ticker": ticker,
            "mention_label": ticker,
            "status": status,
            "result": None,
            "volume": volume,
            "open_interest": 5.0,
        }
    )
    return row


def _candle(ticker: str, price: float) -> dict:
    row = {column: None for column in CANDLE_COLUMNS}
    row.update(
        {
            "market_ticker": ticker,
            "timestamp": pd.Timestamp("2026-07-09T12:00:00Z"),
            "yes_price": price,
            "price_source": "trade_close",
            "volume": 1.0,
        }
    )
    return row


def _metric(ticker: str, status: str = "old") -> dict:
    row = {column: None for column in ANALYTICS_COLUMNS}
    row.update(
        {
            "event_ticker": "EV",
            "market_ticker": ticker,
            "mention_label": ticker,
            "status": status,
            "market_volume": 1.0,
            "observed_candle_count": 1,
        }
    )
    return row


def test_new_market_analytics_row_is_created() -> None:
    markets = pd.DataFrame([_market("M1")], columns=MARKET_COLUMNS)
    candles = pd.DataFrame([_candle("M1", 0.7)], columns=CANDLE_COLUMNS)
    rows = build_metric_rows_for_markets(markets, candles, ["M1"])
    assert rows.iloc[0]["market_ticker"] == "M1"
    assert rows.iloc[0]["closing_probability"] == 0.7


def test_affected_existing_metric_row_is_replaced_and_unaffected_remains() -> None:
    existing = pd.DataFrame([_metric("M1"), _metric("M2")], columns=ANALYTICS_COLUMNS)
    markets = pd.DataFrame([_market("M1", status="settled"), _market("M2")], columns=MARKET_COLUMNS)
    candles = pd.DataFrame([_candle("M1", 0.8), _candle("M2", 0.2)], columns=CANDLE_COLUMNS)
    merged, _result, affected = refresh_market_metrics(
        existing,
        markets,
        candles,
        analytics_affected=["M1"],
        metadata_affected=[],
    )
    assert affected == ["M1"]
    assert merged.set_index("market_ticker").loc["M1", "status"] == "settled"
    assert merged.set_index("market_ticker").loc["M2", "status"] == "old"


def test_metadata_only_market_update_refreshes_metric_metadata() -> None:
    existing = pd.DataFrame([_metric("M1", status="active")], columns=ANALYTICS_COLUMNS)
    markets = pd.DataFrame([_market("M1", status="settled", volume=99.0)], columns=MARKET_COLUMNS)
    candles = pd.DataFrame([_candle("M1", 0.8)], columns=CANDLE_COLUMNS)
    merged, _result, affected = refresh_market_metrics(
        existing,
        markets,
        candles,
        analytics_affected=[],
        metadata_affected=["M1"],
    )
    row = merged.iloc[0]
    assert affected == ["M1"]
    assert row["status"] == "settled"
    assert row["market_volume"] == 99.0


def test_analytics_merge_is_idempotent() -> None:
    existing = pd.DataFrame([_metric("M1", status="active")], columns=ANALYTICS_COLUMNS)
    markets = pd.DataFrame([_market("M1", status="active")], columns=MARKET_COLUMNS)
    candles = pd.DataFrame([_candle("M1", 0.8)], columns=CANDLE_COLUMNS)
    merged, _result, _affected = refresh_market_metrics(
        existing,
        markets,
        candles,
        analytics_affected=["M1"],
        metadata_affected=["M1"],
    )
    merged_again, _result, _affected = refresh_market_metrics(
        merged,
        markets,
        candles,
        analytics_affected=["M1"],
        metadata_affected=["M1"],
    )
    assert len(merged_again) == 1
    assert not merged_again.duplicated("market_ticker").any()
