from __future__ import annotations

import pandas as pd
import pytest

from src.tournament.bracket import get_matches_by_round
from src.tournament.match_mapper import (
    build_mapping_report,
    map_events_to_matches,
    normalize_team_name,
    parse_match_label,
)
from src.tournament.matches import KnockoutMatch


def fixture_matches() -> list[dict]:
    return [
        {
            "match_id": "r32_01",
            "round": "r32",
            "round_order": 1,
            "scheduled_time": "2026-06-28T00:00:00Z",
            "team_1": "France",
            "team_2": "Morocco",
            "team_1_score": None,
            "team_2_score": None,
            "status": "fixture_known",
            "winner": None,
        },
        {
            "match_id": "qf_01",
            "round": "qf",
            "round_order": 3,
            "scheduled_time": "2026-07-09T00:00:00Z",
            "team_1": "United States",
            "team_2": "Belgium",
            "team_1_score": None,
            "team_2_score": None,
            "status": "fixture_known",
            "winner": None,
        },
    ]


def events(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def test_exact_team_pair_matching() -> None:
    mapping, _report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "KXWCMENTION-26JUN28FRAMAR",
                    "match_label": "France vs Morocco",
                    "event_subtitle": "France vs Morocco",
                    "is_match_event": True,
                }
            ]
        ),
        fixture_matches(),
    )

    assert mapping.iloc[0]["mapping_status"] == "mapped"
    assert mapping.iloc[0]["match_id"] == "r32_01"


def test_reversed_team_order_still_matches() -> None:
    mapping, _report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "KXWCMENTION-26JUN28MARFRA",
                    "match_label": "Morocco vs France",
                    "event_subtitle": "Morocco vs France",
                    "is_match_event": True,
                }
            ]
        ),
        fixture_matches(),
    )

    assert mapping.iloc[0]["mapping_status"] == "mapped"
    assert mapping.iloc[0]["match_id"] == "r32_01"


def test_explicit_alias_normalization_works() -> None:
    assert normalize_team_name(" USA ") == "United States"

    mapping, _report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "KXWCMENTION-26JUL09USABEL",
                    "match_label": "USA vs Belgium",
                    "event_subtitle": "USA vs Belgium",
                    "is_match_event": True,
                }
            ]
        ),
        fixture_matches(),
    )

    assert mapping.iloc[0]["mapping_status"] == "mapped"
    assert mapping.iloc[0]["match_id"] == "qf_01"


def test_group_stage_event_is_classified_as_non_knockout() -> None:
    mapping, _report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "KXWCMENTION-26JUN11MEXRSA",
                    "match_label": "Mexico vs South Africa FIFA World Cup Match",
                    "event_subtitle": "Mexico vs South Africa FIFA World Cup Match",
                    "is_match_event": True,
                }
            ]
        ),
        fixture_matches(),
    )

    assert mapping.iloc[0]["mapping_status"] == "non_knockout"


def test_unknown_team_pair_is_unmapped() -> None:
    mapping, _report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "KXWCMENTION-26JUL09ATLWAK",
                    "match_label": "Atlantis vs Wakanda",
                    "event_subtitle": "Atlantis vs Wakanda",
                    "is_match_event": True,
                }
            ]
        ),
        fixture_matches(),
    )

    assert mapping.iloc[0]["mapping_status"] == "unmapped"


def test_duplicate_tournament_matches_produce_ambiguity() -> None:
    duplicate_matches = fixture_matches() + [
        {
            **fixture_matches()[0],
            "match_id": "r32_99",
        }
    ]

    mapping, report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "KXWCMENTION-26JUN28FRAMAR",
                    "match_label": "France vs Morocco",
                    "event_subtitle": "France vs Morocco",
                    "is_match_event": True,
                }
            ]
        ),
        duplicate_matches,
    )

    assert mapping.iloc[0]["mapping_status"] == "ambiguous"
    assert report["ambiguous_count"] == 1


def test_duplicate_kalshi_event_mapping_to_one_match_is_detected() -> None:
    mapping, report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "EVENT1",
                    "match_label": "France vs Morocco",
                    "event_subtitle": "France vs Morocco",
                    "is_match_event": True,
                },
                {
                    "event_ticker": "EVENT2",
                    "match_label": "Morocco vs France",
                    "event_subtitle": "Morocco vs France",
                    "is_match_event": True,
                },
            ]
        ),
        fixture_matches(),
    )

    report = build_mapping_report(mapping)
    assert report["duplicate_mapping_count"] == 1
    assert report["duplicate_match_mappings"] == {"r32_01": ["EVENT1", "EVENT2"]}


def test_normal_team_a_vs_team_b_parsing_works() -> None:
    assert parse_match_label("  France vs Morocco ") == ("France", "Morocco")


def test_malformed_match_labels_are_handled_cleanly() -> None:
    assert parse_match_label("France against Morocco") is None

    mapping, _report = map_events_to_matches(
        events(
            [
                {
                    "event_ticker": "BAD",
                    "match_label": "France against Morocco",
                    "event_subtitle": "France against Morocco",
                    "is_match_event": True,
                }
            ]
        ),
        fixture_matches(),
    )
    assert mapping.iloc[0]["mapping_status"] == "unmapped"


def test_round_filtering_returns_correct_matches() -> None:
    matches = [
        KnockoutMatch(
            match_id="r32_01",
            round="r32",
            round_order=1,
            scheduled_time=None,
            team_1="A",
            team_2="B",
            team_1_score=None,
            team_2_score=None,
            status="fixture_known",
            winner=None,
        ),
        KnockoutMatch(
            match_id="qf_01",
            round="qf",
            round_order=3,
            scheduled_time=None,
            team_1="C",
            team_2="D",
            team_1_score=None,
            team_2_score=None,
            status="fixture_known",
            winner=None,
        ),
    ]

    qf_matches = get_matches_by_round("qf", matches)
    assert [match.match_id for match in qf_matches] == ["qf_01"]
