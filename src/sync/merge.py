from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


class SyncMergeConflict(RuntimeError):
    """Raised when an incremental merge would corrupt canonical keys."""


MARKET_IDENTITY_FIELDS = ["market_ticker", "event_ticker"]
MARKET_REFRESHABLE_FIELDS = [
    "status",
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
    "updated_time",
    "close_time",
    "expected_expiration_time",
    "expiration_time",
    "can_close_early",
    "early_close_condition",
]
EVENT_REFRESHABLE_FIELDS = [
    "event_title",
    "event_subtitle",
    "category",
    "competition",
    "competition_scope",
    "last_updated_ts",
    "match_label",
    "is_match_event",
]


@dataclass(frozen=True)
class MergeResult:
    dataframe: pd.DataFrame
    added_keys: list[str]
    refreshed_keys: list[str]
    conflicts: list[dict[str, Any]]


def _equal_values(left: Any, right: Any) -> bool:
    if pd.isna(left) and pd.isna(right):
        return True
    return left == right


def _validate_unique(df: pd.DataFrame, key_columns: list[str], label: str) -> None:
    duplicated = df.duplicated(key_columns, keep=False)
    if duplicated.any():
        examples = df.loc[duplicated, key_columns].head(10).to_dict("records")
        raise SyncMergeConflict(f"{label} contains duplicate keys: {examples}")


def merge_events(local_df: pd.DataFrame, incoming_df: pd.DataFrame) -> MergeResult:
    if incoming_df.empty:
        return MergeResult(local_df.copy(), [], [], [])
    _validate_unique(local_df, ["event_ticker"], "local events")
    _validate_unique(incoming_df, ["event_ticker"], "incoming events")

    local = local_df.set_index("event_ticker", drop=False).copy()
    added: list[str] = []
    refreshed: list[str] = []
    conflicts: list[dict[str, Any]] = []

    for _, event in incoming_df.iterrows():
        ticker = event["event_ticker"]
        if ticker not in local.index:
            local.loc[ticker, incoming_df.columns] = event
            added.append(str(ticker))
            continue
        if not _equal_values(local.loc[ticker, "series_ticker"], event["series_ticker"]):
            conflicts.append(
                {
                    "event_ticker": ticker,
                    "field": "series_ticker",
                    "local": local.loc[ticker, "series_ticker"],
                    "incoming": event["series_ticker"],
                }
            )
            continue
        changed = False
        for field in EVENT_REFRESHABLE_FIELDS:
            if field in local.columns and field in incoming_df.columns:
                if not _equal_values(local.loc[ticker, field], event[field]):
                    local.loc[ticker, field] = event[field]
                    changed = True
        if changed:
            refreshed.append(str(ticker))

    if conflicts:
        raise SyncMergeConflict(f"Event identity conflicts: {conflicts[:5]}")

    merged = local.reset_index(drop=True)[local_df.columns]
    return MergeResult(
        merged.sort_values("event_ticker").reset_index(drop=True),
        added,
        refreshed,
        conflicts,
    )


def merge_markets(local_df: pd.DataFrame, incoming_df: pd.DataFrame) -> MergeResult:
    if incoming_df.empty:
        return MergeResult(local_df.copy(), [], [], [])
    _validate_unique(local_df, ["market_ticker"], "local markets")
    _validate_unique(incoming_df, ["market_ticker"], "incoming markets")

    local = local_df.set_index("market_ticker", drop=False).copy()
    added: list[str] = []
    refreshed: list[str] = []
    conflicts: list[dict[str, Any]] = []

    for _, market in incoming_df.iterrows():
        ticker = market["market_ticker"]
        if ticker not in local.index:
            local.loc[ticker, incoming_df.columns] = market
            added.append(str(ticker))
            continue
        for field in MARKET_IDENTITY_FIELDS:
            if not _equal_values(local.loc[ticker, field], market[field]):
                conflicts.append(
                    {
                        "market_ticker": ticker,
                        "field": field,
                        "local": local.loc[ticker, field],
                        "incoming": market[field],
                    }
                )
        if conflicts:
            continue
        changed = False
        for field in MARKET_REFRESHABLE_FIELDS:
            if field in local.columns and field in incoming_df.columns:
                if not _equal_values(local.loc[ticker, field], market[field]):
                    local.loc[ticker, field] = market[field]
                    changed = True
        if changed:
            refreshed.append(str(ticker))

    if conflicts:
        raise SyncMergeConflict(f"Market identity conflicts: {conflicts[:5]}")

    merged = local.reset_index(drop=True)[local_df.columns]
    return MergeResult(
        merged.sort_values("market_ticker").reset_index(drop=True),
        added,
        refreshed,
        conflicts,
    )


def _row_signature(row: pd.Series, columns: list[str]) -> tuple[Any, ...]:
    signature = []
    for column in columns:
        value = row[column]
        if pd.isna(value):
            signature.append(None)
        elif isinstance(value, pd.Timestamp):
            signature.append(value.isoformat())
        else:
            signature.append(value)
    return tuple(signature)


def merge_candles(local_df: pd.DataFrame, incoming_df: pd.DataFrame) -> MergeResult:
    if incoming_df.empty:
        return MergeResult(local_df.copy(), [], [], [])
    _validate_unique(local_df, ["market_ticker", "timestamp"], "local candles")
    _validate_unique(incoming_df, ["market_ticker", "timestamp"], "incoming candles")

    local = local_df.copy()
    incoming = incoming_df[local.columns].copy()
    key_cols = ["market_ticker", "timestamp"]
    value_cols = list(local.columns)

    local_indexed = local.set_index(key_cols, drop=False)
    incoming_indexed = incoming.set_index(key_cols, drop=False)
    conflicts: list[dict[str, Any]] = []
    new_rows = []
    deduped_keys: list[str] = []

    for key, incoming_row in incoming_indexed.iterrows():
        if key not in local_indexed.index:
            new_rows.append(incoming_row)
            continue
        local_row = local_indexed.loc[key]
        if isinstance(local_row, pd.DataFrame):
            raise SyncMergeConflict(f"Local candles contain duplicate key {key}")
        differing_fields = []
        for column in value_cols:
            if not _equal_values(local_row[column], incoming_row[column]):
                differing_fields.append(column)
        if differing_fields:
            conflicts.append(
                {
                    "market_ticker": key[0],
                    "timestamp": key[1],
                    "differing_fields": differing_fields,
                    "local_values": {
                        field: local_row[field] for field in differing_fields
                    },
                    "incoming_values": {
                        field: incoming_row[field] for field in differing_fields
                    },
                }
            )
        else:
            deduped_keys.append(f"{key[0]}|{key[1]}")

    if conflicts:
        raise SyncMergeConflict(f"Candle merge conflicts: {conflicts[:3]}")

    appended = pd.DataFrame(new_rows, columns=local.columns) if new_rows else local.iloc[0:0]
    merged = pd.concat([local, appended], ignore_index=True)
    merged = merged.sort_values(["market_ticker", "timestamp"]).reset_index(drop=True)
    _validate_unique(merged, ["market_ticker", "timestamp"], "merged candles")
    return MergeResult(
        merged,
        sorted(appended["market_ticker"].dropna().astype(str).unique().tolist()),
        deduped_keys,
        [],
    )


def merge_market_metrics(local_df: pd.DataFrame, incoming_df: pd.DataFrame) -> MergeResult:
    if incoming_df.empty:
        return MergeResult(local_df.copy(), [], [], [])
    _validate_unique(local_df, ["market_ticker"], "local metrics")
    _validate_unique(incoming_df, ["market_ticker"], "incoming metrics")

    local_indexed = local_df.set_index("market_ticker", drop=False)
    incoming_tickers = set(incoming_df["market_ticker"].astype(str))
    unchanged = local_indexed[~local_indexed["market_ticker"].astype(str).isin(incoming_tickers)]
    added = sorted(incoming_tickers - set(local_df["market_ticker"].astype(str)))
    refreshed = sorted(incoming_tickers & set(local_df["market_ticker"].astype(str)))
    merged = pd.concat([unchanged.reset_index(drop=True), incoming_df], ignore_index=True)
    merged = merged[local_df.columns].sort_values("market_ticker").reset_index(drop=True)
    _validate_unique(merged, ["market_ticker"], "merged metrics")
    return MergeResult(merged, added, refreshed, [])


def write_parquet_atomic(df: pd.DataFrame, path: Path, *, run_id: str) -> Path:
    temp_path = path.with_name(f"{path.name}.{run_id}.tmp")
    df.to_parquet(temp_path, index=False)
    pd.read_parquet(temp_path)
    temp_path.replace(path)
    return path


def commit_prepared_parquets(
    prepared: dict[Path, pd.DataFrame],
    *,
    run_id: str,
    backup_dir: Path,
) -> None:
    backup_dir.mkdir(parents=True, exist_ok=True)
    backups: dict[Path, Path] = {}
    try:
        for path in prepared:
            backup = backup_dir / path.name
            if path.exists():
                shutil.copy2(path, backup)
                backups[path] = backup
        for path, df in prepared.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            write_parquet_atomic(df, path, run_id=run_id)
    except Exception:
        for path, backup in backups.items():
            if backup.exists():
                shutil.copy2(backup, path)
        raise
