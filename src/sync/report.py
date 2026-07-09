from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from src.utils.datetime_utils import utc_now


@dataclass
class SyncReport:
    sync_run_id: str
    started_at: str
    completed_at: str | None = None
    series_ticker: str = "KXWCMENTION"
    dry_run: bool = False
    event_filter: str | None = None
    events_before: int = 0
    events_after: int = 0
    new_events: list[str] = field(default_factory=list)
    markets_before: int = 0
    markets_after: int = 0
    new_markets: list[str] = field(default_factory=list)
    candles_before: int = 0
    candles_after: int = 0
    new_candle_rows: int = 0
    markets_checked_for_candles: int = 0
    markets_with_new_candles: list[str] = field(default_factory=list)
    markets_with_zero_new_candles: int = 0
    market_records_refreshed: list[str] = field(default_factory=list)
    analytics_rows_recalculated: int = 0
    analytics_metadata_rows_refreshed: int = 0
    tournament_mapping_changes: list[str] = field(default_factory=list)
    integrity_conflicts: list[dict[str, Any]] = field(default_factory=list)
    failures: list[dict[str, Any]] = field(default_factory=list)
    duration_seconds: float | None = None
    remote_events_discovered: int = 0
    remote_markets_discovered: int = 0
    candle_failures: dict[str, str] = field(default_factory=dict)
    merge_conflicts: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def complete(self, duration_seconds: float) -> None:
        self.completed_at = utc_now().isoformat()
        self.duration_seconds = duration_seconds

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def new_sync_run_id(now=None) -> str:
    current = utc_now() if now is None else now
    return current.strftime("%Y%m%dT%H%M%SZ")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True, default=str)
        f.write("\n")


def write_sync_report(path: Path, report: SyncReport) -> None:
    write_json(path, report.to_dict())
