from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from config.settings import (
    KALSHI_SERIES_TICKER,
    PROCESSED_DATA_DIR,
    SYNC_STATE_PATH,
)
from src.api.kalshi_client import KalshiClient, KalshiClientError
from src.processing.normalize_candles import CANDLE_COLUMNS, normalize_candles
from src.processing.normalize_events import normalize_events
from src.processing.normalize_markets import normalize_markets
from src.sync.analytics_sync import refresh_market_metrics
from src.sync.candle_sync import (
    CandleRequest,
    build_candle_request,
    fetch_candles_for_requests,
)
from src.sync.discovery import discover_events, discover_markets
from src.sync.merge import (
    SyncMergeConflict,
    commit_prepared_parquets,
    merge_candles,
    merge_events,
    merge_markets,
)
from src.sync.raw_store import sync_run_dir, write_raw_sync_payloads
from src.sync.report import SyncReport, new_sync_run_id, write_json, write_sync_report
from src.sync.state import (
    CANDLES_PATH,
    EVENTS_PATH,
    MARKETS_PATH,
    METRICS_PATH,
    LocalSyncState,
    inspect_local_state,
)
from src.utils.datetime_utils import utc_now


@dataclass(frozen=True)
class SyncOptions:
    dry_run: bool = False
    event_ticker: str | None = None
    series_ticker: str = KALSHI_SERIES_TICKER
    period_interval: int = 1
    request_delay_seconds: float = 0.20


def _unwrap_event(payload: dict[str, Any]) -> dict[str, Any]:
    event = payload.get("event")
    return event if isinstance(event, dict) else payload


def _unwrap_market(payload: dict[str, Any]) -> dict[str, Any]:
    market = payload.get("market")
    return market if isinstance(market, dict) else payload


def _with_429_retries(call, *, retries: int = 4):
    for attempt in range(retries + 1):
        try:
            return call()
        except KalshiClientError as exc:
            if exc.status_code != 429 or attempt == retries:
                raise
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("unreachable retry state")


def _remote_events(client: KalshiClient, options: SyncOptions) -> list[dict[str, Any]]:
    if options.event_ticker:
        return [_unwrap_event(_with_429_retries(lambda: client.get_event(options.event_ticker)))]
    return _with_429_retries(lambda: client.list_events(options.series_ticker))


def _remote_markets_for_events(
    client: KalshiClient,
    event_tickers: list[str],
) -> list[dict[str, Any]]:
    markets: list[dict[str, Any]] = []
    for event_ticker in event_tickers:
        markets.extend(_with_429_retries(lambda event_ticker=event_ticker: client.list_markets(event_ticker)))
    return markets


def _candle_state_lookup(state: LocalSyncState) -> dict[str, pd.Series]:
    return {
        str(row["market_ticker"]): row
        for _, row in state.candle_state.iterrows()
    }


def _market_lookup(markets: pd.DataFrame) -> dict[str, pd.Series]:
    return {str(row["market_ticker"]): row for _, row in markets.iterrows()}


def _build_candle_requests(
    markets_df: pd.DataFrame,
    candle_state: dict[str, pd.Series],
    *,
    cutoff_payload: dict[str, Any] | None,
    options: SyncOptions,
) -> list[CandleRequest]:
    requests: list[CandleRequest] = []
    for _, market in markets_df.sort_values("market_ticker").iterrows():
        ticker = str(market["market_ticker"])
        request = build_candle_request(
            market,
            candle_state.get(ticker),
            cutoff_payload=cutoff_payload,
            period_interval=options.period_interval,
        )
        if request is not None:
            requests.append(request)
    return requests


def _normalize_incremental_candles(
    market_candles: list[dict[str, Any]],
    local_market_tickers: set[str],
) -> pd.DataFrame:
    if not market_candles:
        return pd.DataFrame(columns=CANDLE_COLUMNS)
    normalized = normalize_candles({"market_candles": market_candles})
    if normalized.empty:
        return normalized
    # Only count truly new rows after the one-period overlap; merge handles exact duplicates.
    return normalized[normalized["market_ticker"].notna()].copy()


def _incoming_new_candle_keys(
    local_candles: pd.DataFrame, incoming_candles: pd.DataFrame
) -> pd.DataFrame:
    if incoming_candles.empty:
        return incoming_candles.copy()
    local_keys = local_candles[["market_ticker", "timestamp"]].drop_duplicates()
    incoming = incoming_candles.copy()
    marked = incoming.merge(
        local_keys.assign(_already_local=True),
        on=["market_ticker", "timestamp"],
        how="left",
    )
    return marked[marked["_already_local"].isna()].drop(columns=["_already_local"])


def _write_sync_state(sync_run_id: str) -> None:
    write_json(
        SYNC_STATE_PATH,
        {
            "sync_run_id": sync_run_id,
            "last_successful_sync_at": utc_now().isoformat(),
        },
    )


def _metadata_changed_tickers(
    before: pd.DataFrame,
    after: pd.DataFrame,
    refreshed_tickers: list[str],
) -> list[str]:
    if not refreshed_tickers:
        return []
    metadata_fields = ["status", "result", "volume", "open_interest"]
    before_lookup = before.set_index("market_ticker", drop=False)
    after_lookup = after.set_index("market_ticker", drop=False)
    changed: list[str] = []
    for ticker in refreshed_tickers:
        if ticker not in before_lookup.index or ticker not in after_lookup.index:
            continue
        for field in metadata_fields:
            if field not in before.columns:
                continue
            left = before_lookup.loc[ticker, field]
            right = after_lookup.loc[ticker, field]
            if (pd.isna(left) and pd.isna(right)) or left == right:
                continue
            changed.append(ticker)
            break
    return sorted(set(changed))


def run_incremental_sync(
    client: KalshiClient,
    *,
    options: SyncOptions,
    sync_run_id: str | None = None,
) -> SyncReport:
    start = time.perf_counter()
    run_id = sync_run_id or new_sync_run_id()
    report = SyncReport(
        sync_run_id=run_id,
        started_at=utc_now().isoformat(),
        series_ticker=options.series_ticker,
        dry_run=options.dry_run,
        event_filter=options.event_ticker,
    )
    run_dir = sync_run_dir(run_id)

    state = inspect_local_state()
    report.events_before = len(state.events)
    report.markets_before = len(state.markets)
    report.candles_before = len(state.candles)
    report.events_after = report.events_before
    report.markets_after = report.markets_before
    report.candles_after = report.candles_before

    remote_events = _remote_events(client, options)
    report.remote_events_discovered = len(remote_events)
    event_discovery = discover_events(remote_events, state.events)
    report.new_events = event_discovery.new_event_tickers

    event_tickers = [
        str(event.get("event_ticker"))
        for event in remote_events
        if event.get("event_ticker")
    ]
    if options.event_ticker and options.event_ticker not in event_tickers:
        event_tickers = [options.event_ticker]

    remote_markets = _remote_markets_for_events(client, event_tickers)
    report.remote_markets_discovered = len(remote_markets)
    market_discovery = discover_markets(remote_markets, state.markets)
    report.new_markets = market_discovery.new_market_tickers

    normalized_events = normalize_events(remote_events)
    normalized_markets = normalize_markets(
        remote_markets, series_ticker=options.series_ticker
    )

    cutoff_payload: dict[str, Any] | None = None
    try:
        cutoff_payload = client.get_historical_cutoff_timestamps()
    except KalshiClientError as exc:
        report.failures.append(
            {
                "category": "historical_cutoff_fetch_failure",
                "message": str(exc),
            }
        )

    market_merge = merge_markets(state.markets, normalized_markets)
    merged_markets = market_merge.dataframe
    report.market_records_refreshed = market_merge.refreshed_keys
    metadata_affected = _metadata_changed_tickers(
        state.markets, merged_markets, market_merge.refreshed_keys
    )

    local_candle_lookup = _candle_state_lookup(state)
    candle_markets = normalized_markets
    if not options.event_ticker:
        candle_markets = merged_markets
    candle_requests = _build_candle_requests(
        candle_markets,
        local_candle_lookup,
        cutoff_payload=cutoff_payload,
        options=options,
    )
    report.markets_checked_for_candles = len(candle_requests)

    should_fetch_candles = not options.dry_run or bool(options.event_ticker)
    if should_fetch_candles:
        candle_fetch = fetch_candles_for_requests(
            client,
            candle_requests,
            series_ticker=options.series_ticker,
            request_delay_seconds=options.request_delay_seconds,
        )
    else:
        from src.sync.candle_sync import CandleFetchResult

        candle_fetch = CandleFetchResult(
            market_candles=[],
            failures={},
            markets_attempted=len(candle_requests),
            markets_with_candles=0,
            markets_with_zero_candles=len(candle_requests),
        )
        report.notes.append(
            "Full dry-run skipped candle downloads; markets_checked_for_candles shows request scope."
        )
    report.candle_failures = candle_fetch.failures
    for ticker, message in candle_fetch.failures.items():
        report.failures.append(
            {"category": "remote_candle_fetch_failure", "market_ticker": ticker, "message": message}
        )

    incoming_candles = _normalize_incremental_candles(
        candle_fetch.market_candles, state.market_tickers
    )
    incoming_new_candles = _incoming_new_candle_keys(state.candles, incoming_candles)

    event_merge = merge_events(state.events, normalized_events)
    merged_events = event_merge.dataframe
    candle_merge = merge_candles(state.candles, incoming_candles)
    merged_candles = candle_merge.dataframe
    report.new_candle_rows = len(merged_candles) - len(state.candles)
    report.markets_with_new_candles = sorted(
        set(incoming_new_candles["market_ticker"].dropna().astype(str))
    )
    report.markets_with_zero_new_candles = max(
        0, len(candle_requests) - len(report.markets_with_new_candles) - len(candle_fetch.failures)
    )

    analytics_affected = set(report.markets_with_new_candles) | set(report.new_markets)
    metrics_df, metrics_merge, affected_metrics = refresh_market_metrics(
        state.market_metrics,
        merged_markets,
        merged_candles,
        analytics_affected=analytics_affected,
        metadata_affected=metadata_affected,
    )
    report.analytics_rows_recalculated = len(set(analytics_affected))
    report.analytics_metadata_rows_refreshed = len(set(metadata_affected) - set(analytics_affected))

    report.events_after = len(merged_events)
    report.markets_after = len(merged_markets)
    report.candles_after = len(merged_candles)

    if not options.dry_run:
        write_raw_sync_payloads(
            run_dir,
            events=remote_events,
            markets=remote_markets,
            market_candles=candle_fetch.market_candles,
            manifest={
                **report.to_dict(),
                "historical_cutoff": cutoff_payload,
                "candle_requests": [request.__dict__ for request in candle_requests],
            },
        )
        prepared = {
            EVENTS_PATH: merged_events,
            MARKETS_PATH: merged_markets,
            CANDLES_PATH: merged_candles,
            METRICS_PATH: metrics_df,
        }
        commit_prepared_parquets(
            prepared,
            run_id=run_id,
            backup_dir=run_dir / "backups",
        )
        _write_sync_state(run_id)
        report.complete(time.perf_counter() - start)
        write_sync_report(run_dir / "sync_report.json", report)
    else:
        report.complete(time.perf_counter() - start)

    return report


def run_sync_with_new_client(*, options: SyncOptions, sync_run_id: str | None = None) -> SyncReport:
    with KalshiClient() as client:
        return run_incremental_sync(client, options=options, sync_run_id=sync_run_id)
