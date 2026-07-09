from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config.settings import KALSHI_SERIES_TICKER, RAW_DATA_DIR
from src.api.kalshi_client import KalshiClient, KalshiClientError


DEFAULT_REQUEST_DELAY_SECONDS = 0.25


@dataclass
class MarketIngestionResult:
    markets: list[dict[str, Any]]
    failed_events: dict[str, str]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def raw_markets_path(series_ticker: str = KALSHI_SERIES_TICKER) -> Path:
    return RAW_DATA_DIR / "markets" / f"{series_ticker}_markets.json"


def ingest_markets_for_events(
    client: KalshiClient,
    events: list[dict[str, Any]],
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
    request_delay_seconds: float = DEFAULT_REQUEST_DELAY_SECONDS,
    rate_limit_retries: int = 5,
) -> MarketIngestionResult:
    markets: list[dict[str, Any]] = []
    failed_events: dict[str, str] = {}

    for event in events:
        event_ticker = event.get("event_ticker")
        if not event_ticker:
            failed_events["<missing event_ticker>"] = "Event record missing event_ticker"
            continue

        event_markets: list[dict[str, Any]] | None = None
        for attempt in range(rate_limit_retries + 1):
            try:
                event_markets = client.list_markets(str(event_ticker))
                break
            except KalshiClientError as exc:
                if exc.status_code != 429 or attempt == rate_limit_retries:
                    failed_events[str(event_ticker)] = str(exc)
                    break
                time.sleep(2 * (attempt + 1))

        if event_markets is None:
            if request_delay_seconds:
                time.sleep(request_delay_seconds)
            continue

        for market in event_markets:
            enriched_market = dict(market)
            enriched_market.setdefault("series_ticker", series_ticker)
            markets.append(enriched_market)

        if request_delay_seconds:
            time.sleep(request_delay_seconds)

    return MarketIngestionResult(markets=markets, failed_events=failed_events)


def save_raw_markets(
    result: MarketIngestionResult,
    path: Path | None = None,
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
) -> Path:
    target = path or raw_markets_path(series_ticker)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "series_ticker": series_ticker,
        "fetch_timestamp": utc_now_iso(),
        "markets": result.markets,
        "failed_events": result.failed_events,
    }
    with target.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    return target


def load_raw_markets(path: Path | None = None) -> dict[str, Any]:
    target = path or raw_markets_path()
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)
