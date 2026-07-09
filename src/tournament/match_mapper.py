from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from config.settings import PROCESSED_DATA_DIR
from src.tournament.matches import knockout_matches_to_dataframe


TEAM_ALIASES = {
    "usa": "United States",
    "united states": "United States",
    "congo dr": "DR Congo",
    "dr congo": "DR Congo",
    "korea republic": "South Korea",
    "south korea": "South Korea",
}

MAPPING_STATUSES = {"mapped", "unmapped", "ambiguous", "non_knockout"}


@dataclass(frozen=True)
class EventMapping:
    event_ticker: str
    match_label: str | None
    match_id: str | None
    mapping_status: str
    diagnostics: str


def normalize_team_name(team_name: str | None) -> str | None:
    if team_name is None:
        return None
    stripped = " ".join(str(team_name).strip().split())
    if not stripped:
        return None
    comparison = stripped.casefold()
    return TEAM_ALIASES.get(comparison, stripped)


def team_pair_key(team_1: str | None, team_2: str | None) -> tuple[str, str] | None:
    normalized = [normalize_team_name(team_1), normalize_team_name(team_2)]
    if not normalized[0] or not normalized[1]:
        return None
    return tuple(sorted([normalized[0].casefold(), normalized[1].casefold()]))


def parse_match_label(match_label: str | None) -> tuple[str, str] | None:
    if not match_label:
        return None
    cleaned = re.sub(r"\s+FIFA World Cup Match\s*$", "", str(match_label).strip())
    parts = re.split(r"\s+vs\s+", cleaned, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) != 2:
        return None
    team_1 = normalize_team_name(parts[0])
    team_2 = normalize_team_name(parts[1])
    if not team_1 or not team_2:
        return None
    return team_1, team_2


def _event_date(event_ticker: str | None) -> pd.Timestamp | None:
    if not event_ticker:
        return None
    match = re.search(r"26([A-Z]{3})(\d{2})", event_ticker)
    if not match:
        return None
    month_lookup = {
        "JAN": 1,
        "FEB": 2,
        "MAR": 3,
        "APR": 4,
        "MAY": 5,
        "JUN": 6,
        "JUL": 7,
        "AUG": 8,
        "SEP": 9,
        "OCT": 10,
        "NOV": 11,
        "DEC": 12,
    }
    month = month_lookup.get(match.group(1))
    if not month:
        return None
    return pd.Timestamp(year=2026, month=month, day=int(match.group(2)), tz="UTC")


def _knockout_date_bounds(matches_df: pd.DataFrame) -> tuple[pd.Timestamp, pd.Timestamp]:
    scheduled = pd.to_datetime(matches_df["scheduled_time"], utc=True, errors="coerce")
    known = scheduled.dropna()
    return known.min().normalize(), known.max().normalize()


def _is_non_knockout_event(row: pd.Series, matches_df: pd.DataFrame) -> bool:
    event_date = _event_date(row.get("event_ticker"))
    if event_date is None:
        return False
    start, end = _knockout_date_bounds(matches_df)
    return event_date.normalize() < start or event_date.normalize() > end


def _build_pair_index(matches_df: pd.DataFrame) -> dict[tuple[str, str], list[str]]:
    index: dict[tuple[str, str], list[str]] = {}
    for _, match in matches_df.iterrows():
        key = team_pair_key(match.get("team_1"), match.get("team_2"))
        if key is None:
            continue
        index.setdefault(key, []).append(str(match["match_id"]))
    return index


def map_events_to_matches(
    events_df: pd.DataFrame,
    knockout_matches: list[dict[str, Any]] | pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    matches_df = (
        knockout_matches.copy()
        if isinstance(knockout_matches, pd.DataFrame)
        else knockout_matches_to_dataframe(knockout_matches)
    )
    pair_index = _build_pair_index(matches_df)
    mapping_rows: list[dict[str, Any]] = []

    for _, event in events_df.iterrows():
        event_ticker = str(event.get("event_ticker"))
        match_label = event.get("match_label") or event.get("event_subtitle")

        if not bool(event.get("is_match_event")):
            if "world cup final" in str(match_label).casefold():
                mapping_rows.append(
                    {
                        "event_ticker": event_ticker,
                        "match_label": match_label,
                        "match_id": "f_01",
                        "mapping_status": "mapped",
                        "diagnostics": "special World Cup Final event mapped to final slot",
                    }
                )
            else:
                mapping_rows.append(
                    {
                        "event_ticker": event_ticker,
                        "match_label": match_label,
                        "match_id": None,
                        "mapping_status": "non_knockout",
                        "diagnostics": "not a team-vs-team match event",
                    }
                )
            continue

        parsed = parse_match_label(match_label)
        if parsed is None:
            mapping_rows.append(
                {
                    "event_ticker": event_ticker,
                    "match_label": match_label,
                    "match_id": None,
                    "mapping_status": "unmapped",
                    "diagnostics": "malformed match label",
                }
            )
            continue

        key = team_pair_key(*parsed)
        candidate_match_ids = pair_index.get(key, [])
        if len(candidate_match_ids) == 1:
            mapping_rows.append(
                {
                    "event_ticker": event_ticker,
                    "match_label": match_label,
                    "match_id": candidate_match_ids[0],
                    "mapping_status": "mapped",
                    "diagnostics": "exact normalized team-pair match",
                }
            )
        elif len(candidate_match_ids) > 1:
            mapping_rows.append(
                {
                    "event_ticker": event_ticker,
                    "match_label": match_label,
                    "match_id": None,
                    "mapping_status": "ambiguous",
                    "diagnostics": f"multiple knockout matches for team pair: {candidate_match_ids}",
                }
            )
        elif _is_non_knockout_event(event, matches_df):
            mapping_rows.append(
                {
                    "event_ticker": event_ticker,
                    "match_label": match_label,
                    "match_id": None,
                    "mapping_status": "non_knockout",
                    "diagnostics": "event date outside primary knockout fixture window",
                }
            )
        else:
            mapping_rows.append(
                {
                    "event_ticker": event_ticker,
                    "match_label": match_label,
                    "match_id": None,
                    "mapping_status": "unmapped",
                    "diagnostics": "no knockout match with normalized team pair",
                }
            )

    mapping_df = pd.DataFrame(mapping_rows)
    report = build_mapping_report(mapping_df)
    return mapping_df, report


def build_mapping_report(mapping_df: pd.DataFrame) -> dict[str, Any]:
    status_counts = mapping_df["mapping_status"].value_counts().to_dict()
    duplicate_groups = (
        mapping_df[
            (mapping_df["mapping_status"] == "mapped") & mapping_df["match_id"].notna()
        ]
        .groupby("match_id")["event_ticker"]
        .apply(list)
    )
    duplicates = {
        match_id: tickers
        for match_id, tickers in duplicate_groups.items()
        if len(tickers) > 1
    }
    return {
        "mapped_knockout_count": int(status_counts.get("mapped", 0)),
        "non_knockout_count": int(status_counts.get("non_knockout", 0)),
        "unmapped_count": int(status_counts.get("unmapped", 0)),
        "ambiguous_count": int(status_counts.get("ambiguous", 0)),
        "duplicate_mapping_count": len(duplicates),
        "unmapped_event_tickers": mapping_df.loc[
            mapping_df["mapping_status"] == "unmapped", "event_ticker"
        ].tolist(),
        "ambiguous_event_tickers": mapping_df.loc[
            mapping_df["mapping_status"] == "ambiguous", "event_ticker"
        ].tolist(),
        "duplicate_match_mappings": duplicates,
    }


def build_mapped_knockout_dataframe(
    matches: list[dict[str, Any]],
    mapping_df: pd.DataFrame,
) -> pd.DataFrame:
    matches_df = knockout_matches_to_dataframe(matches)
    mapped = mapping_df[mapping_df["mapping_status"] == "mapped"][
        ["match_id", "event_ticker", "mapping_status"]
    ].rename(columns={"event_ticker": "kalshi_event_ticker"})
    duplicates = mapped[mapped.duplicated("match_id", keep=False)]
    if not duplicates.empty:
        duplicate_ids = sorted(duplicates["match_id"].unique())
        mapped = mapped[~mapped["match_id"].isin(duplicate_ids)]

    output = matches_df.merge(mapped, on="match_id", how="left")
    output["mapping_status"] = output["mapping_status"].fillna("unmapped")
    return output[
        [
            "match_id",
            "round",
            "round_order",
            "scheduled_time",
            "team_1",
            "team_2",
            "team_1_score",
            "team_2_score",
            "status",
            "winner",
            "kalshi_event_ticker",
            "mapping_status",
        ]
    ]


def save_mapping_report(report: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")
