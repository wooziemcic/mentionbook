from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class EventDiscovery:
    remote_events: list[dict[str, Any]]
    new_event_tickers: list[str]
    existing_event_tickers: list[str]


@dataclass(frozen=True)
class MarketDiscovery:
    remote_markets: list[dict[str, Any]]
    new_market_tickers: list[str]
    existing_market_tickers: list[str]


def _event_ticker(event: dict[str, Any]) -> str | None:
    value = event.get("event_ticker")
    return str(value) if value else None


def _market_ticker(market: dict[str, Any]) -> str | None:
    value = market.get("ticker") or market.get("market_ticker")
    return str(value) if value else None


def discover_events(
    remote_events: list[dict[str, Any]], local_events_df: pd.DataFrame
) -> EventDiscovery:
    local = set(local_events_df["event_ticker"].dropna().astype(str))
    new: list[str] = []
    existing: list[str] = []
    for event in remote_events:
        ticker = _event_ticker(event)
        if not ticker:
            continue
        if ticker in local:
            existing.append(ticker)
        else:
            new.append(ticker)
    return EventDiscovery(
        remote_events=remote_events,
        new_event_tickers=sorted(set(new)),
        existing_event_tickers=sorted(set(existing)),
    )


def discover_markets(
    remote_markets: list[dict[str, Any]], local_markets_df: pd.DataFrame
) -> MarketDiscovery:
    local = set(local_markets_df["market_ticker"].dropna().astype(str))
    new: list[str] = []
    existing: list[str] = []
    for market in remote_markets:
        ticker = _market_ticker(market)
        if not ticker:
            continue
        if ticker in local:
            existing.append(ticker)
        else:
            new.append(ticker)
    return MarketDiscovery(
        remote_markets=remote_markets,
        new_market_tickers=sorted(set(new)),
        existing_market_tickers=sorted(set(existing)),
    )
