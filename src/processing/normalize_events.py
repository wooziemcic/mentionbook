from __future__ import annotations

from typing import Any

import pandas as pd


EVENT_COLUMNS = [
    "series_ticker",
    "event_ticker",
    "event_title",
    "event_subtitle",
    "category",
    "competition",
    "competition_scope",
    "last_updated_ts",
    "match_label",
    "is_match_event",
]


def _metadata_value(event: dict[str, Any], key: str) -> Any:
    metadata = event.get("product_metadata") or {}
    if isinstance(metadata, dict):
        return metadata.get(key)
    return None


def is_match_event_subtitle(event_subtitle: str | None) -> bool:
    """Treat subtitles containing ' vs ' as match events; no team parsing in Phase 3."""
    return bool(event_subtitle and " vs " in event_subtitle)


def normalize_events(events: list[dict[str, Any]]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for event in events:
        event_subtitle = event.get("sub_title")
        is_match_event = is_match_event_subtitle(event_subtitle)
        rows.append(
            {
                "series_ticker": event.get("series_ticker"),
                "event_ticker": event.get("event_ticker"),
                "event_title": event.get("title"),
                "event_subtitle": event_subtitle,
                "category": event.get("category"),
                "competition": _metadata_value(event, "competition"),
                "competition_scope": _metadata_value(event, "competition_scope"),
                "last_updated_ts": pd.to_datetime(
                    event.get("last_updated_ts"), utc=True, errors="coerce"
                ),
                "match_label": event_subtitle,
                "is_match_event": is_match_event,
            }
        )

    return pd.DataFrame(rows, columns=EVENT_COLUMNS)


def save_events_parquet(events_df: pd.DataFrame, path: str) -> None:
    events_df.to_parquet(path, index=False)
