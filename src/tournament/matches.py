from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from config.settings import PROJECT_ROOT


KNOCKOUT_SOURCE_PATH = PROJECT_ROOT / "data" / "source" / "tournament" / "knockout_matches.json"

ROUND_LABELS = {
    "r32": "Round of 32",
    "r16": "Round of 16",
    "qf": "Quarterfinals",
    "sf": "Semifinals",
    "f": "Final",
}

ROUND_ORDER = {"r32": 1, "r16": 2, "qf": 3, "sf": 4, "f": 5}


@dataclass(frozen=True)
class KnockoutMatch:
    match_id: str
    round: str
    round_order: int
    scheduled_time: pd.Timestamp | None
    team_1: str | None
    team_2: str | None
    team_1_score: int | None
    team_2_score: int | None
    status: str
    winner: str | None
    kalshi_event_ticker: str | None = None
    mapping_status: str | None = None


def _none_if_missing(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    if value is pd.NaT:
        return None
    return value


def _to_match(row: dict[str, Any]) -> KnockoutMatch:
    scheduled_time = pd.to_datetime(row.get("scheduled_time"), utc=True, errors="coerce")
    return KnockoutMatch(
        match_id=str(row["match_id"]),
        round=str(row["round"]),
        round_order=int(row["round_order"]),
        scheduled_time=None if pd.isna(scheduled_time) else scheduled_time,
        team_1=_none_if_missing(row.get("team_1")),
        team_2=_none_if_missing(row.get("team_2")),
        team_1_score=_none_if_missing(row.get("team_1_score")),
        team_2_score=_none_if_missing(row.get("team_2_score")),
        status=str(row.get("status") or "unknown"),
        winner=_none_if_missing(row.get("winner")),
        kalshi_event_ticker=_none_if_missing(row.get("kalshi_event_ticker")),
        mapping_status=_none_if_missing(row.get("mapping_status")),
    )


def load_knockout_match_source(path: Path = KNOCKOUT_SOURCE_PATH) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    return list(payload["matches"])


def knockout_matches_to_dataframe(matches: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(matches)
    if df.empty:
        return df
    df["scheduled_time"] = pd.to_datetime(df["scheduled_time"], utc=True, errors="coerce")
    return df.sort_values(["round_order", "scheduled_time", "match_id"]).reset_index(drop=True)


def load_knockout_matches(path: Path = KNOCKOUT_SOURCE_PATH) -> list[KnockoutMatch]:
    return [_to_match(row) for row in load_knockout_match_source(path)]


def get_matches_for_round(
    round_id: str, matches: list[KnockoutMatch] | None = None
) -> list[KnockoutMatch]:
    source = matches if matches is not None else load_knockout_matches()
    return [match for match in source if match.round == round_id]


def get_match_by_id(
    match_id: str, matches: list[KnockoutMatch] | None = None
) -> KnockoutMatch | None:
    source = matches if matches is not None else load_knockout_matches()
    for match in source:
        if match.match_id == match_id:
            return match
    return None
