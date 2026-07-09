from __future__ import annotations

import pandas as pd

from src.sync.discovery import discover_events, discover_markets


def test_new_remote_event_is_detected() -> None:
    local = pd.DataFrame({"event_ticker": ["KXWCMENTION-OLD"]})
    result = discover_events(
        [{"event_ticker": "KXWCMENTION-OLD"}, {"event_ticker": "KXWCMENTION-NEW"}],
        local,
    )
    assert result.new_event_tickers == ["KXWCMENTION-NEW"]
    assert result.existing_event_tickers == ["KXWCMENTION-OLD"]


def test_new_market_detected_by_market_ticker_and_existing_not_duplicated() -> None:
    local = pd.DataFrame({"market_ticker": ["KXWCMENTION-OLD-MESS"]})
    result = discover_markets(
        [
            {"ticker": "KXWCMENTION-OLD-MESS"},
            {"ticker": "KXWCMENTION-OLD-ZIDA"},
            {"ticker": "KXWCMENTION-OLD-ZIDA"},
        ],
        local,
    )
    assert result.new_market_tickers == ["KXWCMENTION-OLD-ZIDA"]
    assert result.existing_market_tickers == ["KXWCMENTION-OLD-MESS"]
