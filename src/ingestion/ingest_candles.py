from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from config.settings import KALSHI_SERIES_TICKER, RAW_DATA_DIR
from src.api.kalshi_client import KalshiClient, KalshiClientError


ONE_MINUTE = 1
MAX_CANDLE_WINDOW_SECONDS = 3 * 24 * 60 * 60
DEFAULT_REQUEST_DELAY_SECONDS = 0.10


@dataclass
class CandleIngestionResult:
    market_candles: list[dict[str, Any]]
    failed_markets: dict[str, str]
    markets_attempted: int
    markets_with_candles: int
    markets_with_zero_candles: int


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def raw_candles_path(series_ticker: str = KALSHI_SERIES_TICKER) -> Path:
    return RAW_DATA_DIR / "candles" / f"{series_ticker}_candles"


def _parse_ts(value: Any) -> int | None:
    if not value:
        return None
    parsed = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(parsed):
        return None
    return int(parsed.timestamp())


def candle_window_for_market(market: dict[str, Any], *, now_ts: int | None = None) -> tuple[int, int] | None:
    now = int(time.time()) if now_ts is None else now_ts
    start_ts = (
        _parse_ts(market.get("open_time"))
        or _parse_ts(market.get("created_time"))
        or _parse_ts(market.get("updated_time"))
    )
    if start_ts is None:
        return None

    lifecycle_end = (
        _parse_ts(market.get("close_time"))
        or _parse_ts(market.get("expiration_time"))
        or _parse_ts(market.get("expected_expiration_time"))
    )
    end_ts = min(now, lifecycle_end) if lifecycle_end else now
    if end_ts <= start_ts:
        return None
    return start_ts, end_ts


def _chunks(start_ts: int, end_ts: int) -> list[tuple[int, int]]:
    chunks: list[tuple[int, int]] = []
    chunk_start = start_ts
    while chunk_start <= end_ts:
        chunk_end = min(end_ts, chunk_start + MAX_CANDLE_WINDOW_SECONDS - 60)
        chunks.append((chunk_start, chunk_end))
        chunk_start = chunk_end + 60
    return chunks


def _should_try_historical(error: KalshiClientError) -> bool:
    message = str(error).lower()
    return (
        error.status_code in {404, 410}
        or "historical" in message
        or "archived" in message
        or "not found" in message
    )


def _request_with_rate_limit_retries(
    fetch,
    *,
    retries: int = 3,
) -> dict[str, Any]:
    for attempt in range(retries + 1):
        try:
            return fetch()
        except KalshiClientError as exc:
            if exc.status_code != 429 or attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable retry state")


def _get_market_candles(
    client: KalshiClient,
    *,
    series_ticker: str,
    market_ticker: str,
    start_ts: int,
    end_ts: int,
    period_interval: int,
) -> tuple[list[dict[str, Any]], str]:
    candles: list[dict[str, Any]] = []
    source = "live"

    for chunk_start, chunk_end in _chunks(start_ts, end_ts):
        try:
            response = _request_with_rate_limit_retries(
                lambda: client.get_market_candlesticks(
                    series_ticker,
                    market_ticker,
                    start_ts=chunk_start,
                    end_ts=chunk_end,
                    period_interval=period_interval,
                )
            )
        except KalshiClientError as exc:
            if not _should_try_historical(exc):
                raise
            response = _request_with_rate_limit_retries(
                lambda: client.get_historical_market_candlesticks(
                    market_ticker,
                    start_ts=chunk_start,
                    end_ts=chunk_end,
                    period_interval=period_interval,
                )
            )
            source = "historical"

        candles.extend(response.get("candlesticks", []))

    return candles, source


def ingest_candles_for_markets(
    client: KalshiClient,
    markets: list[dict[str, Any]],
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
    period_interval: int = ONE_MINUTE,
    request_delay_seconds: float = DEFAULT_REQUEST_DELAY_SECONDS,
    now_ts: int | None = None,
) -> CandleIngestionResult:
    market_candles: list[dict[str, Any]] = []
    failed_markets: dict[str, str] = {}
    markets_attempted = 0
    markets_with_candles = 0
    markets_with_zero_candles = 0

    for market in markets:
        market_ticker = market.get("ticker") or market.get("market_ticker")
        if not market_ticker:
            failed_markets["<missing market_ticker>"] = "Market record missing ticker"
            continue

        markets_attempted += 1
        window = candle_window_for_market(market, now_ts=now_ts)
        if window is None:
            markets_with_zero_candles += 1
            market_candles.append(
                {
                    "series_ticker": series_ticker,
                    "event_ticker": market.get("event_ticker"),
                    "market_ticker": market_ticker,
                    "source": "not_requested",
                    "reason": "no_useful_time_window",
                    "candlesticks": [],
                }
            )
            continue

        start_ts, end_ts = window
        try:
            candles, source = _get_market_candles(
                client,
                series_ticker=series_ticker,
                market_ticker=str(market_ticker),
                start_ts=start_ts,
                end_ts=end_ts,
                period_interval=period_interval,
            )
        except KalshiClientError as exc:
            failed_markets[str(market_ticker)] = str(exc)
            if request_delay_seconds:
                time.sleep(request_delay_seconds)
            continue

        if candles:
            markets_with_candles += 1
        else:
            markets_with_zero_candles += 1

        market_candles.append(
            {
                "series_ticker": series_ticker,
                "event_ticker": market.get("event_ticker"),
                "market_ticker": market_ticker,
                "source": source,
                "start_ts": start_ts,
                "end_ts": end_ts,
                "period_interval": period_interval,
                "candlesticks": candles,
            }
        )
        if request_delay_seconds:
            time.sleep(request_delay_seconds)

    return CandleIngestionResult(
        market_candles=market_candles,
        failed_markets=failed_markets,
        markets_attempted=markets_attempted,
        markets_with_candles=markets_with_candles,
        markets_with_zero_candles=markets_with_zero_candles,
    )


def save_raw_candles(
    result: CandleIngestionResult,
    path: Path | None = None,
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
) -> Path:
    target = path or raw_candles_path(series_ticker)
    target.mkdir(parents=True, exist_ok=True)

    for old_chunk in target.glob("*.json"):
        old_chunk.unlink()

    grouped: dict[str, list[dict[str, Any]]] = {}
    for market_entry in result.market_candles:
        event_ticker = str(market_entry.get("event_ticker") or "unknown_event")
        grouped.setdefault(event_ticker, []).append(market_entry)

    chunk_files: list[str] = []
    for event_ticker, market_candles in sorted(grouped.items()):
        chunk_path = target / f"{event_ticker}.json"
        chunk_payload = {
            "series_ticker": series_ticker,
            "event_ticker": event_ticker,
            "market_candles": market_candles,
        }
        with chunk_path.open("w", encoding="utf-8") as f:
            json.dump(chunk_payload, f, separators=(",", ":"), sort_keys=True)
        chunk_files.append(chunk_path.name)

    manifest = {
        "series_ticker": series_ticker,
        "fetch_timestamp": utc_now_iso(),
        "raw_persistence": "chunked JSON files by event for Phase 3",
        "markets_attempted": result.markets_attempted,
        "markets_with_candles": result.markets_with_candles,
        "markets_with_zero_candles": result.markets_with_zero_candles,
        "failed_markets": result.failed_markets,
        "chunk_files": chunk_files,
    }
    with (target / "manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    return target


def load_raw_candles(path: Path | None = None) -> dict[str, Any]:
    target = path or raw_candles_path()
    if target.is_file():
        with target.open("r", encoding="utf-8") as f:
            return json.load(f)

    manifest_path = target / "manifest.json"
    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    market_candles: list[dict[str, Any]] = []
    for chunk_file in manifest.get("chunk_files", []):
        with (target / chunk_file).open("r", encoding="utf-8") as f:
            chunk = json.load(f)
        market_candles.extend(chunk.get("market_candles", []))

    return {**manifest, "market_candles": market_candles}
