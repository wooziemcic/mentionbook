from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PROCESSED_DATA_DIR
from src.tournament.match_mapper import (
    build_mapped_knockout_dataframe,
    map_events_to_matches,
    save_mapping_report,
)
from src.tournament.matches import ROUND_LABELS, load_knockout_match_source


EVENTS_PARQUET = PROCESSED_DATA_DIR / "markets" / "events.parquet"
TOURNAMENT_DIR = PROCESSED_DATA_DIR / "tournament"
KNOCKOUT_PARQUET = TOURNAMENT_DIR / "knockout_matches.parquet"
MAPPING_REPORT_JSON = TOURNAMENT_DIR / "match_mapping_report.json"


def main() -> None:
    TOURNAMENT_DIR.mkdir(parents=True, exist_ok=True)

    events_df = pd.read_parquet(EVENTS_PARQUET)
    knockout_source = load_knockout_match_source()
    mapping_df, report = map_events_to_matches(events_df, knockout_source)
    knockout_df = build_mapped_knockout_dataframe(knockout_source, mapping_df)

    knockout_df.to_parquet(KNOCKOUT_PARQUET, index=False)
    save_mapping_report(report, MAPPING_REPORT_JSON)

    print("MentionBook tournament mapping complete")
    print()
    print(f"Knockout matches: {len(knockout_df)}")
    print(f"Mapped Kalshi events: {report['mapped_knockout_count']}")
    print(f"Non-knockout events: {report['non_knockout_count']}")
    print(f"Unmapped events: {report['unmapped_count']}")
    print(f"Ambiguous events: {report['ambiguous_count']}")
    print(f"Duplicate mappings: {report['duplicate_mapping_count']}")
    print()
    print("Processed files:")
    print(f"  {KNOCKOUT_PARQUET}")
    print(f"  {MAPPING_REPORT_JSON}")
    print()

    readback = pd.read_parquet(KNOCKOUT_PARQUET)
    print(f"knockout parquet rows: {len(readback)}")
    print(f"knockout parquet columns: {list(readback.columns)}")
    print("matches grouped by round:")
    grouped = readback.groupby("round")["match_id"].count().to_dict()
    for round_id, label in ROUND_LABELS.items():
        print(f"  {label}: {grouped.get(round_id, 0)}")

    if report["unmapped_event_tickers"]:
        print()
        print("Unmapped event tickers:")
        for ticker in report["unmapped_event_tickers"][:20]:
            print(f"  {ticker}")

    if report["ambiguous_event_tickers"]:
        print()
        print("Ambiguous event tickers:")
        for ticker in report["ambiguous_event_tickers"][:20]:
            print(f"  {ticker}")

    if report["duplicate_match_mappings"]:
        print()
        print("Duplicate match mappings:")
        for match_id, tickers in report["duplicate_match_mappings"].items():
            print(f"  {match_id}: {tickers}")


if __name__ == "__main__":
    main()
