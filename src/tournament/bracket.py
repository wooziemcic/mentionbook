from __future__ import annotations

from dataclasses import dataclass

from src.tournament.matches import KnockoutMatch, ROUND_LABELS, load_knockout_matches


NEXT_MATCH_BY_ID = {
    "r32_01": "r16_01",
    "r32_02": "r16_01",
    "r32_03": "r16_02",
    "r32_04": "r16_02",
    "r32_05": "r16_03",
    "r32_06": "r16_03",
    "r32_07": "r16_04",
    "r32_08": "r16_04",
    "r32_09": "r16_05",
    "r32_10": "r16_05",
    "r32_11": "r16_06",
    "r32_12": "r16_06",
    "r32_13": "r16_07",
    "r32_14": "r16_07",
    "r32_15": "r16_08",
    "r32_16": "r16_08",
    "r16_01": "qf_01",
    "r16_02": "qf_01",
    "r16_03": "qf_02",
    "r16_04": "qf_02",
    "r16_05": "qf_03",
    "r16_06": "qf_03",
    "r16_07": "qf_04",
    "r16_08": "qf_04",
    "qf_01": "sf_01",
    "qf_02": "sf_01",
    "qf_03": "sf_02",
    "qf_04": "sf_02",
    "sf_01": "f_01",
    "sf_02": "f_01",
    "f_01": None,
}


@dataclass(frozen=True)
class BracketMatch:
    match_id: str
    round: str
    next_match_id: str | None
    match: KnockoutMatch


def get_rounds() -> list[dict[str, str]]:
    return [{"round": round_id, "label": label} for round_id, label in ROUND_LABELS.items()]


def get_bracket_matches(
    matches: list[KnockoutMatch] | None = None,
) -> list[BracketMatch]:
    source = matches if matches is not None else load_knockout_matches()
    return [
        BracketMatch(
            match_id=match.match_id,
            round=match.round,
            next_match_id=NEXT_MATCH_BY_ID.get(match.match_id),
            match=match,
        )
        for match in source
    ]


def get_matches_by_round(
    round_id: str,
    matches: list[KnockoutMatch] | None = None,
) -> list[BracketMatch]:
    return [match for match in get_bracket_matches(matches) if match.round == round_id]
