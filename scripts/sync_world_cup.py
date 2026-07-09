from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import SYNC_LOCK_PATH
from src.sync.lock import SyncLock, SyncLockError
from src.sync.report import new_sync_run_id
from src.sync.runner import SyncOptions, run_sync_with_new_client


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Incrementally sync MentionBook data.")
    parser.add_argument("--dry-run", action="store_true", help="Discover changes without mutating processed data.")
    parser.add_argument("--event", help="Restrict market/candle sync work to one Kalshi event ticker.")
    parser.add_argument(
        "--no-delay",
        action="store_true",
        help="Disable the small request delay between candle requests.",
    )
    return parser.parse_args()


def print_summary(report) -> None:
    mode = " DRY RUN" if report.dry_run else ""
    print(f"MentionBook incremental sync{mode} complete")
    print()
    print(f"Sync run: {report.sync_run_id}")
    if report.event_filter:
        print(f"Event filter: {report.event_filter}")
    print()
    print("Events:")
    print(f"{report.events_before:,} -> {report.events_after:,}")
    print(f"New events: {len(report.new_events):,}")
    print()
    print("Markets:")
    print(f"{report.markets_before:,} -> {report.markets_after:,}")
    print(f"New markets: {len(report.new_markets):,}")
    if report.new_markets:
        preview = ", ".join(report.new_markets[:8])
        suffix = " ..." if len(report.new_markets) > 8 else ""
        print(f"New market tickers: {preview}{suffix}")
    print()
    print("Candles:")
    print(f"{report.candles_before:,} -> {report.candles_after:,}")
    print(f"New candle rows: {report.new_candle_rows:,}")
    print()
    print(f"Markets checked for candles: {report.markets_checked_for_candles:,}")
    print(f"Markets with new candles: {len(report.markets_with_new_candles):,}")
    print(f"Markets with zero new candles: {report.markets_with_zero_new_candles:,}")
    print(f"Market records refreshed: {len(report.market_records_refreshed):,}")
    print(f"Analytics rows recalculated: {report.analytics_rows_recalculated:,}")
    print(f"Metadata rows refreshed: {report.analytics_metadata_rows_refreshed:,}")
    print(f"Integrity conflicts: {len(report.integrity_conflicts):,}")
    print(f"Failures: {len(report.failures):,}")
    for note in report.notes:
        print(f"Note: {note}")
    if report.duration_seconds is not None:
        print(f"Duration: {report.duration_seconds:.1f}s")


def main() -> None:
    args = parse_args()
    run_id = new_sync_run_id()
    options = SyncOptions(
        dry_run=args.dry_run,
        event_ticker=args.event,
        request_delay_seconds=0.0 if args.no_delay else 0.20,
    )

    try:
        if args.dry_run:
            report = run_sync_with_new_client(options=options, sync_run_id=run_id)
        else:
            with SyncLock(SYNC_LOCK_PATH, sync_run_id=run_id):
                report = run_sync_with_new_client(options=options, sync_run_id=run_id)
    except SyncLockError as exc:
        raise SystemExit(f"Sync lock unavailable: {exc}") from exc

    print_summary(report)


if __name__ == "__main__":
    main()
