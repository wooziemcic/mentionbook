from __future__ import annotations

import pandas as pd
import pytest

from src.processing.normalize_candles import CANDLE_COLUMNS
from src.processing.normalize_events import EVENT_COLUMNS
from src.sync.merge import (
    SyncMergeConflict,
    commit_prepared_parquets,
    merge_candles,
    merge_events,
)


def _candle(ticker: str, ts: str, price: float = 0.5) -> dict:
    row = {column: None for column in CANDLE_COLUMNS}
    row.update(
        {
            "market_ticker": ticker,
            "timestamp": pd.Timestamp(ts),
            "yes_price": price,
            "price_source": "trade_close",
            "volume": 1.0,
            "open_interest": 2.0,
        }
    )
    return row


def test_identical_overlapping_candle_rows_deduplicate() -> None:
    local = pd.DataFrame([_candle("M1", "2026-07-09T12:00:00Z")], columns=CANDLE_COLUMNS)
    incoming = local.copy()
    result = merge_candles(local, incoming)
    assert len(result.dataframe) == 1
    assert result.refreshed_keys


def test_conflicting_overlapping_candle_rows_raise_conflict() -> None:
    local = pd.DataFrame([_candle("M1", "2026-07-09T12:00:00Z", 0.5)], columns=CANDLE_COLUMNS)
    incoming = pd.DataFrame([_candle("M1", "2026-07-09T12:00:00Z", 0.6)], columns=CANDLE_COLUMNS)
    with pytest.raises(SyncMergeConflict):
        merge_candles(local, incoming)


def test_new_candle_rows_append_sorted_and_key_unique() -> None:
    local = pd.DataFrame([_candle("M1", "2026-07-09T12:00:00Z")], columns=CANDLE_COLUMNS)
    incoming = pd.DataFrame(
        [
            _candle("M2", "2026-07-09T12:00:00Z"),
            _candle("M1", "2026-07-09T12:01:00Z"),
        ],
        columns=CANDLE_COLUMNS,
    )
    result = merge_candles(local, incoming)
    assert len(result.dataframe) == 3
    assert not result.dataframe.duplicated(["market_ticker", "timestamp"]).any()
    assert result.dataframe["market_ticker"].tolist() == ["M1", "M1", "M2"]


def test_candle_merge_is_idempotent() -> None:
    local = pd.DataFrame([_candle("M1", "2026-07-09T12:00:00Z")], columns=CANDLE_COLUMNS)
    once = merge_candles(local, local.copy()).dataframe
    twice = merge_candles(once, local.copy()).dataframe
    assert len(twice) == 1


def test_event_merge_is_idempotent() -> None:
    row = {column: None for column in EVENT_COLUMNS}
    row.update({"series_ticker": "KXWCMENTION", "event_ticker": "EV1"})
    local = pd.DataFrame([row], columns=EVENT_COLUMNS)
    result = merge_events(local, local.copy())
    assert len(result.dataframe) == 1
    assert result.added_keys == []


def test_failed_prepared_merge_preserves_original_files(tmp_path, monkeypatch) -> None:
    first = tmp_path / "first.parquet"
    second = tmp_path / "second.parquet"
    original_first = pd.DataFrame({"value": [1]})
    original_second = pd.DataFrame({"value": [10]})
    original_first.to_parquet(first, index=False)
    original_second.to_parquet(second, index=False)
    updated_first = pd.DataFrame({"value": [2]})
    updated_second = pd.DataFrame({"value": [20]})

    calls = []

    def fake_write(df, path, *, run_id):
        calls.append(path.name)
        if path == first:
            df.to_parquet(path, index=False)
            return path
        raise RuntimeError("boom")

    monkeypatch.setattr("src.sync.merge.write_parquet_atomic", fake_write)
    with pytest.raises(RuntimeError):
        commit_prepared_parquets(
            {first: updated_first, second: updated_second},
            run_id="test",
            backup_dir=tmp_path / "backups",
        )
    assert pd.read_parquet(first)["value"].tolist() == [1]
    assert pd.read_parquet(second)["value"].tolist() == [10]
