from __future__ import annotations

from pathlib import Path
from typing import Any

from config.settings import RAW_DATA_DIR
from src.sync.report import write_json


def sync_run_dir(sync_run_id: str) -> Path:
    return RAW_DATA_DIR / "sync" / sync_run_id


def write_raw_sync_payloads(
    run_dir: Path,
    *,
    events: list[dict[str, Any]],
    markets: list[dict[str, Any]],
    market_candles: list[dict[str, Any]],
    manifest: dict[str, Any],
) -> None:
    write_json(run_dir / "events.json", {"events": events})
    write_json(run_dir / "markets.json", {"markets": markets})

    grouped: dict[str, list[dict[str, Any]]] = {}
    for entry in market_candles:
        event_ticker = str(entry.get("event_ticker") or "unknown_event")
        grouped.setdefault(event_ticker, []).append(entry)

    chunk_files: list[str] = []
    for event_ticker, entries in sorted(grouped.items()):
        file_name = f"{event_ticker}.json"
        write_json(
            run_dir / "candles" / file_name,
            {"event_ticker": event_ticker, "market_candles": entries},
        )
        chunk_files.append(file_name)

    write_json(run_dir / "sync_manifest.json", {**manifest, "candle_chunk_files": chunk_files})
