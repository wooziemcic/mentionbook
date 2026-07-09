from __future__ import annotations

import pandas as pd
import pytest

from src.processing.normalize_markets import MARKET_COLUMNS
from src.sync.merge import SyncMergeConflict, merge_markets


def _market_row(ticker: str, event_ticker: str = "EV", **updates) -> dict:
    row = {column: None for column in MARKET_COLUMNS}
    row.update(
        {
            "series_ticker": "KXWCMENTION",
            "event_ticker": event_ticker,
            "market_ticker": ticker,
            "market_title": ticker,
            "mention_label": ticker.rsplit("-", 1)[-1],
            "status": "active",
            "result": None,
            "last_price": 0.4,
            "volume": 10.0,
            "open_interest": 5.0,
        }
    )
    row.update(updates)
    return row


def test_market_identity_conflict_is_detected() -> None:
    local = pd.DataFrame([_market_row("M1", event_ticker="EV1")], columns=MARKET_COLUMNS)
    incoming = pd.DataFrame([_market_row("M1", event_ticker="EV2")], columns=MARKET_COLUMNS)
    with pytest.raises(SyncMergeConflict):
        merge_markets(local, incoming)


def test_mutable_market_fields_refresh_correctly() -> None:
    local = pd.DataFrame([_market_row("M1", status="active", volume=10.0)], columns=MARKET_COLUMNS)
    incoming = pd.DataFrame([_market_row("M1", status="settled", volume=25.0)], columns=MARKET_COLUMNS)
    result = merge_markets(local, incoming)
    row = result.dataframe.iloc[0]
    assert row["status"] == "settled"
    assert row["volume"] == 25.0
    assert result.refreshed_keys == ["M1"]


def test_market_merge_is_idempotent() -> None:
    local = pd.DataFrame([_market_row("M1")], columns=MARKET_COLUMNS)
    result = merge_markets(local, local.copy())
    assert len(result.dataframe) == 1
    assert result.added_keys == []
    assert result.refreshed_keys == []
