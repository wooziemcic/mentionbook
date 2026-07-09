from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config.settings import KALSHI_SERIES_TICKER, RAW_DATA_DIR
from src.api.kalshi_client import KalshiClient


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def raw_events_path(series_ticker: str = KALSHI_SERIES_TICKER) -> Path:
    return RAW_DATA_DIR / "events" / f"{series_ticker}_events.json"


def save_raw_events(
    events: list[dict[str, Any]],
    path: Path | None = None,
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
) -> Path:
    target = path or raw_events_path(series_ticker)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "series_ticker": series_ticker,
        "fetch_timestamp": utc_now_iso(),
        "events": events,
    }
    with target.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    return target


def load_raw_events(path: Path | None = None) -> dict[str, Any]:
    target = path or raw_events_path()
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)


def discover_events(
    client: KalshiClient,
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
) -> list[dict[str, Any]]:
    return client.list_events(series_ticker)


def discover_and_save_events(
    client: KalshiClient,
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
    path: Path | None = None,
) -> tuple[list[dict[str, Any]], Path]:
    events = discover_events(client, series_ticker=series_ticker)
    saved_path = save_raw_events(events, path, series_ticker=series_ticker)
    return events, saved_path
