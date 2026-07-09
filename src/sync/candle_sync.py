from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import pandas as pd

from config.settings import KALSHI_SERIES_TICKER
from src.api.kalshi_client import KalshiClient, KalshiClientError
from src.sync.time_utils import to_unix_seconds, utc_timestamp
from src.utils.datetime_utils import utc_now


ONE_MINUTE_SECONDS = 60
DEFAULT_PERIOD_INTERVAL = 1
MAX_CANDLE_WINDOW_SECONDS = 3 * 24 * 60 * 60


@dataclass(frozen=True)
class CandleRequest:
    market_ticker: str
    event_ticker: str | None
    start_ts: int
    end_ts: int
    period_interval: int
    endpoint: str
    reason: str


@dataclass(frozen=True)
class CandleFetchResult:
    market_candles: list[dict[str, Any]]
    failures: dict[str, str]
    markets_attempted: int
    markets_with_candles: int
    markets_with_zero_candles: int


def request_start_for_market(
    market: pd.Series | dict[str, Any],
    candle_state_row: pd.Series | dict[str, Any] | None,
    *,
    period_interval: int = DEFAULT_PERIOD_INTERVAL,
) -> pd.Timestamp | None:
    if candle_state_row is not None:
        last_local = utc_timestamp(
            dict(candle_state_row).get("last_local_candle_ts")
        )
        if last_local is not None:
            return last_local - pd.Timedelta(minutes=period_interval)

    market_dict = dict(market)
    for field in ["open_time", "created_time", "updated_time"]:
        timestamp = utc_timestamp(market_dict.get(field))
        if timestamp is not None:
            return timestamp
    return None


def request_end_for_market(
    market: pd.Series | dict[str, Any],
    *,
    now: pd.Timestamp | None = None,
) -> pd.Timestamp | None:
    current = utc_now() if now is None else utc_timestamp(now)
    market_dict = dict(market)
    lifecycle_candidates = [
        utc_timestamp(market_dict.get(field))
        for field in ["close_time", "expiration_time", "expected_expiration_time"]
    ]
    lifecycle_candidates = [value for value in lifecycle_candidates if value is not None]
    if lifecycle_candidates:
        lifecycle_end = min(lifecycle_candidates)
        if lifecycle_end < current:
            return lifecycle_end
    return current


def market_settlement_proxy(market: pd.Series | dict[str, Any]) -> pd.Timestamp | None:
    market_dict = dict(market)
    for field in ["expiration_time", "close_time", "expected_expiration_time"]:
        timestamp = utc_timestamp(market_dict.get(field))
        if timestamp is not None:
            return timestamp
    return None


def market_uses_historical_endpoint(
    market: pd.Series | dict[str, Any],
    cutoff_payload: dict[str, Any] | None,
) -> bool:
    if not cutoff_payload:
        return False
    cutoff = utc_timestamp(cutoff_payload.get("market_settled_ts"))
    if cutoff is None:
        return False
    settlement_proxy = market_settlement_proxy(market)
    if settlement_proxy is None:
        return False
    status = str(dict(market).get("status") or "").lower()
    is_finalish = status in {"settled", "closed", "finalized", "determined"}
    return is_finalish and settlement_proxy < cutoff


def build_candle_request(
    market: pd.Series | dict[str, Any],
    candle_state_row: pd.Series | dict[str, Any] | None,
    *,
    cutoff_payload: dict[str, Any] | None,
    now: pd.Timestamp | None = None,
    period_interval: int = DEFAULT_PERIOD_INTERVAL,
) -> CandleRequest | None:
    market_dict = dict(market)
    market_ticker = market_dict.get("market_ticker") or market_dict.get("ticker")
    if not market_ticker:
        return None
    start = request_start_for_market(market_dict, candle_state_row, period_interval=period_interval)
    end = request_end_for_market(market_dict, now=now)
    if start is None or end is None or end <= start:
        return None
    endpoint = (
        "historical"
        if market_uses_historical_endpoint(market_dict, cutoff_payload)
        else "current"
    )
    reason = "overlap_after_last_local" if candle_state_row is not None else "new_market_open_time"
    return CandleRequest(
        market_ticker=str(market_ticker),
        event_ticker=market_dict.get("event_ticker"),
        start_ts=to_unix_seconds(start),
        end_ts=to_unix_seconds(end),
        period_interval=period_interval,
        endpoint=endpoint,
        reason=reason,
    )


def _chunks(start_ts: int, end_ts: int) -> list[tuple[int, int]]:
    chunks: list[tuple[int, int]] = []
    chunk_start = start_ts
    while chunk_start <= end_ts:
        chunk_end = min(end_ts, chunk_start + MAX_CANDLE_WINDOW_SECONDS - ONE_MINUTE_SECONDS)
        chunks.append((chunk_start, chunk_end))
        chunk_start = chunk_end + ONE_MINUTE_SECONDS
    return chunks


def _should_fallback_to_historical(error: KalshiClientError) -> bool:
    message = str(error).lower()
    return error.status_code in {404, 410} and (
        "historical" in message or "archived" in message or "not found" in message
    )


def _request_with_rate_limit_retries(fetch, *, retries: int = 3) -> dict[str, Any]:
    for attempt in range(retries + 1):
        try:
            return fetch()
        except KalshiClientError as exc:
            if exc.status_code != 429 or attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable retry state")


def fetch_candles_for_requests(
    client: KalshiClient,
    requests: list[CandleRequest],
    *,
    series_ticker: str = KALSHI_SERIES_TICKER,
    request_delay_seconds: float = 0.05,
) -> CandleFetchResult:
    market_candles: list[dict[str, Any]] = []
    failures: dict[str, str] = {}
    markets_with_candles = 0
    markets_with_zero_candles = 0

    for request in requests:
        candles: list[dict[str, Any]] = []
        endpoint_used = request.endpoint
        try:
            for chunk_start, chunk_end in _chunks(request.start_ts, request.end_ts):
                if endpoint_used == "historical":
                    response = _request_with_rate_limit_retries(
                        lambda: client.get_historical_market_candlesticks(
                            request.market_ticker,
                            start_ts=chunk_start,
                            end_ts=chunk_end,
                            period_interval=request.period_interval,
                        )
                    )
                else:
                    try:
                        response = _request_with_rate_limit_retries(
                            lambda: client.get_market_candlesticks(
                                series_ticker,
                                request.market_ticker,
                                start_ts=chunk_start,
                                end_ts=chunk_end,
                                period_interval=request.period_interval,
                            )
                        )
                    except KalshiClientError as exc:
                        if not _should_fallback_to_historical(exc):
                            raise
                        response = _request_with_rate_limit_retries(
                            lambda: client.get_historical_market_candlesticks(
                                request.market_ticker,
                                start_ts=chunk_start,
                                end_ts=chunk_end,
                                period_interval=request.period_interval,
                            )
                        )
                        endpoint_used = "historical"
                candles.extend(response.get("candlesticks", []))
        except KalshiClientError as exc:
            failures[request.market_ticker] = str(exc)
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
                "event_ticker": request.event_ticker,
                "market_ticker": request.market_ticker,
                "source": endpoint_used,
                "start_ts": request.start_ts,
                "end_ts": request.end_ts,
                "period_interval": request.period_interval,
                "candlesticks": candles,
            }
        )
        if request_delay_seconds:
            time.sleep(request_delay_seconds)

    return CandleFetchResult(
        market_candles=market_candles,
        failures=failures,
        markets_attempted=len(requests),
        markets_with_candles=markets_with_candles,
        markets_with_zero_candles=markets_with_zero_candles,
    )
