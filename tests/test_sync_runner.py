from __future__ import annotations

import pandas as pd
import pytest

from src.analytics.market_movers import ANALYTICS_COLUMNS
from src.processing.normalize_candles import CANDLE_COLUMNS
from src.processing.normalize_events import EVENT_COLUMNS
from src.processing.normalize_markets import MARKET_COLUMNS
from src.sync.runner import SyncOptions, run_incremental_sync
from src.sync.state import LocalSyncState, load_candle_state


def _event(ticker: str = "EV") -> dict:
    row = {column: None for column in EVENT_COLUMNS}
    row.update({"series_ticker": "KXWCMENTION", "event_ticker": ticker})
    return row


def _market(ticker: str = "M1", event_ticker: str = "EV") -> dict:
    row = {column: None for column in MARKET_COLUMNS}
    row.update(
        {
            "series_ticker": "KXWCMENTION",
            "event_ticker": event_ticker,
            "market_ticker": ticker,
            "mention_label": ticker,
            "status": "active",
            "open_time": pd.Timestamp("2026-07-09T12:00:00Z"),
            "close_time": pd.Timestamp("2026-07-09T13:00:00Z"),
            "volume": 1.0,
            "open_interest": 1.0,
        }
    )
    return row


def _metric(ticker: str = "M1") -> dict:
    row = {column: None for column in ANALYTICS_COLUMNS}
    row.update({"event_ticker": "EV", "market_ticker": ticker, "mention_label": ticker})
    return row


def _state() -> LocalSyncState:
    events = pd.DataFrame([_event()], columns=EVENT_COLUMNS)
    markets = pd.DataFrame([_market()], columns=MARKET_COLUMNS)
    candles = pd.DataFrame(columns=CANDLE_COLUMNS)
    metrics = pd.DataFrame([_metric()], columns=ANALYTICS_COLUMNS)
    return LocalSyncState(events, markets, candles, metrics, load_candle_state(candles))


class FakeClient:
    def __init__(self) -> None:
        self.market_calls: list[str] = []

    def get_event(self, event_ticker: str):
        return {"event": {"event_ticker": event_ticker, "series_ticker": "KXWCMENTION"}}

    def list_events(self, series_ticker: str):
        return [{"event_ticker": "EV", "series_ticker": series_ticker}]

    def list_markets(self, event_ticker: str):
        self.market_calls.append(event_ticker)
        return [
            {
                "ticker": "M1",
                "event_ticker": event_ticker,
                "title": "M1",
                "yes_sub_title": "M1",
                "status": "active",
                "open_time": "2026-07-09T12:00:00Z",
                "close_time": "2026-07-09T13:00:00Z",
                "volume_fp": "1.00",
                "open_interest_fp": "1.00",
            },
            {
                "ticker": "M2",
                "event_ticker": event_ticker,
                "title": "M2",
                "yes_sub_title": "M2",
                "status": "active",
                "open_time": "2026-07-09T12:00:00Z",
                "close_time": "2026-07-09T13:00:00Z",
                "volume_fp": "1.00",
                "open_interest_fp": "1.00",
            },
        ]

    def get_historical_cutoff_timestamps(self):
        return {"market_settled_ts": "2026-01-01T00:00:00Z"}

    def get_market_candlesticks(self, _series, market_ticker, **_kwargs):
        if market_ticker == "M2":
            return {
                "candlesticks": [
                    {
                        "end_period_ts": 1783602060,
                        "price": {"close_dollars": "0.6500"},
                        "volume_fp": "1.00",
                    }
                ]
            }
        return {"candlesticks": []}


def test_dry_run_does_not_mutate_processed_files(monkeypatch) -> None:
    monkeypatch.setattr("src.sync.runner.inspect_local_state", lambda: _state())
    monkeypatch.setattr(
        "src.sync.runner.commit_prepared_parquets",
        lambda *_args, **_kwargs: pytest.fail("dry-run committed parquet files"),
    )
    monkeypatch.setattr(
        "src.sync.runner.write_raw_sync_payloads",
        lambda *_args, **_kwargs: pytest.fail("dry-run wrote raw sync payloads"),
    )
    report = run_incremental_sync(
        FakeClient(),
        options=SyncOptions(dry_run=True, event_ticker="EV", request_delay_seconds=0),
        sync_run_id="test",
    )
    assert report.dry_run
    assert report.new_markets == ["M2"]
    assert report.markets_after == 2


def test_event_filter_mode_restricts_market_sync_work(monkeypatch) -> None:
    monkeypatch.setattr("src.sync.runner.inspect_local_state", lambda: _state())
    client = FakeClient()
    run_incremental_sync(
        client,
        options=SyncOptions(dry_run=True, event_ticker="EV", request_delay_seconds=0),
        sync_run_id="test",
    )
    assert client.market_calls == ["EV"]


def test_sync_state_version_updates_only_after_successful_commit(monkeypatch) -> None:
    monkeypatch.setattr("src.sync.runner.inspect_local_state", lambda: _state())
    called = {"state": False}
    monkeypatch.setattr(
        "src.sync.runner.commit_prepared_parquets",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("commit failed")),
    )
    monkeypatch.setattr("src.sync.runner.write_raw_sync_payloads", lambda *_args, **_kwargs: None)
    monkeypatch.setattr("src.sync.runner._write_sync_state", lambda _run_id: called.update(state=True))
    with pytest.raises(RuntimeError):
        run_incremental_sync(
            FakeClient(),
            options=SyncOptions(dry_run=False, event_ticker="EV", request_delay_seconds=0),
            sync_run_id="test",
        )
    assert called["state"] is False
