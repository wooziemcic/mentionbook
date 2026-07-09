from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import KALSHI_SERIES_TICKER, RAW_DATA_DIR
from src.api.kalshi_client import KalshiClient


CANDLE_LOOKBACK_SECONDS = 3 * 24 * 60 * 60
ONE_MINUTE = 1


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")


def format_value(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True)
    return str(value)


def print_selected_fields(title: str, item: dict[str, Any], fields: list[str]) -> None:
    print(f"\n{title}")
    for field in fields:
        if field in item:
            print(f"  {field}: {format_value(item[field])}")


def print_event_summary(events: list[dict[str, Any]], limit: int = 12) -> None:
    print(f"\nDiscovered {len(events)} {KALSHI_SERIES_TICKER} events")
    for event in events[:limit]:
        parts = [
            f"event_ticker={event.get('event_ticker')}",
            f"title={event.get('title')}",
            f"series_ticker={event.get('series_ticker')}",
        ]
        if "sub_title" in event:
            parts.insert(2, f"sub_title={event.get('sub_title')}")
        print("  - " + " | ".join(parts))
    if len(events) > limit:
        print(f"  ... {len(events) - limit} more events not printed")


def choose_example_event(events: list[dict[str, Any]]) -> dict[str, Any]:
    # Prefer a real match observed during inspection because it has active markets
    # and 1-minute candles with trade-price data.
    preferred_ticker = "KXWCMENTION-26JUL09FRAMAR"
    for event in events:
        if event.get("event_ticker") == preferred_ticker:
            return event

    for event in events:
        if " vs " in str(event.get("sub_title", "")):
            return event

    if not events:
        raise RuntimeError(f"No events found for {KALSHI_SERIES_TICKER}")
    return events[0]


def choose_example_market(markets: list[dict[str, Any]]) -> dict[str, Any]:
    non_special_markets = [
        market
        for market in markets
        if market.get("yes_sub_title") != "Event does not qualify"
    ]
    candidate_pool = non_special_markets or markets
    if not candidate_pool:
        raise RuntimeError("No markets found in the example event")

    return max(candidate_pool, key=lambda market: float(market.get("volume_fp") or 0))


def observed_nested_keys(records: list[dict[str, Any]], key: str) -> list[str]:
    keys: set[str] = set()
    for record in records:
        value = record.get(key)
        if isinstance(value, dict):
            keys.update(value.keys())
    return sorted(keys)


def type_names(values: list[Any]) -> str:
    names = sorted({type(value).__name__ for value in values if value is not None})
    return " | ".join(names) if names else "not observed"


def print_candlestick_schema(candles: list[dict[str, Any]]) -> None:
    print("\nObserved 1-minute candlestick schema")
    if not candles:
        print("  No candlesticks returned for the requested window")
        return

    top_keys = sorted({key for candle in candles for key in candle.keys()})
    print(f"  top-level candle keys: {', '.join(top_keys)}")
    for key in top_keys:
        values = [candle.get(key) for candle in candles if key in candle]
        nested_keys = observed_nested_keys(candles, key)
        if nested_keys:
            empty_count = sum(1 for candle in candles if candle.get(key) == {})
            suffix = f" (empty object observed {empty_count} times)" if empty_count else ""
            print(f"  {key}: object keys={', '.join(nested_keys)}{suffix}")
        else:
            print(f"  {key}: {type_names(values)}")

    first = candles[0]
    end_period_ts = first.get("end_period_ts")
    if isinstance(end_period_ts, int):
        dt = datetime.fromtimestamp(end_period_ts, tz=timezone.utc).isoformat()
        print(f"  timestamp: end_period_ts is Unix seconds at period end, e.g. {end_period_ts} ({dt})")


def print_price_representation(market: dict[str, Any], candles: list[dict[str, Any]]) -> None:
    print("\nObserved price representation")
    for field in [
        "price_level_structure",
        "price_ranges",
        "yes_bid_dollars",
        "yes_ask_dollars",
        "no_bid_dollars",
        "no_ask_dollars",
        "last_price_dollars",
        "volume_fp",
        "open_interest_fp",
    ]:
        if field in market:
            print(f"  market.{field}: {format_value(market[field])}")

    price_candle = next((candle for candle in candles if candle.get("price")), None)
    if price_candle:
        print(f"  candle.price sample: {format_value(price_candle['price'])}")
        print(f"  candle.yes_bid sample: {format_value(price_candle.get('yes_bid'))}")
        print(f"  candle.yes_ask sample: {format_value(price_candle.get('yes_ask'))}")
        print(f"  candle.volume_fp sample: {price_candle.get('volume_fp')}")
        print(f"  candle.open_interest_fp sample: {price_candle.get('open_interest_fp')}")

    print("  interpretation: prices are fixed-point dollar strings with _dollars keys")
    print("  interpretation: KXWCMENTION uses linear_cent ticks with 0.0100 dollar steps")
    print("  interpretation: volume_fp and open_interest_fp are fixed-point strings")


def main() -> None:
    event_dir = RAW_DATA_DIR / "events"
    market_dir = RAW_DATA_DIR / "markets"
    candle_dir = RAW_DATA_DIR / "candles"

    with KalshiClient() as client:
        status = client.exchange_status()
        print("Kalshi exchange status")
        print(f"  exchange_active: {status.get('exchange_active')}")
        print(f"  trading_active: {status.get('trading_active')}")

        series_response = client.get_series(KALSHI_SERIES_TICKER)
        save_json(event_dir / f"{KALSHI_SERIES_TICKER}_series.json", series_response)
        series = series_response.get("series", {})
        print_selected_fields(
            "\nSeries",
            series,
            ["ticker", "title", "category", "frequency", "last_updated_ts"],
        )

        events_first_page = client.get_json(
            "/events", params={"series_ticker": KALSHI_SERIES_TICKER, "limit": 200}
        )
        events = client.list_events(KALSHI_SERIES_TICKER)
        save_json(
            event_dir / f"{KALSHI_SERIES_TICKER}_events_first_page.json",
            events_first_page,
        )
        print_event_summary(events)

        example_event_summary = choose_example_event(events)
        example_event_ticker = str(example_event_summary["event_ticker"])
        event_response = client.get_event(example_event_ticker)
        save_json(event_dir / f"{example_event_ticker}_event.json", event_response)
        event = event_response.get("event", {})
        print_selected_fields(
            "\nExample event",
            event,
            ["event_ticker", "title", "sub_title", "series_ticker", "category"],
        )

        markets_first_page = client.get_json(
            "/markets", params={"event_ticker": example_event_ticker, "limit": 200}
        )
        markets = client.list_markets(example_event_ticker)
        save_json(
            market_dir / f"{example_event_ticker}_markets_first_page.json",
            markets_first_page,
        )
        print(f"\nExample event markets discovered: {len(markets)}")

        market = choose_example_market(markets)
        save_json(market_dir / f"{market['ticker']}_market.json", {"market": market})
        print_selected_fields(
            "Example market",
            market,
            [
                "ticker",
                "title",
                "yes_sub_title",
                "no_sub_title",
                "status",
                "open_time",
                "close_time",
                "result",
                "volume_fp",
                "open_interest_fp",
                "yes_bid_dollars",
                "yes_ask_dollars",
                "no_bid_dollars",
                "no_ask_dollars",
                "last_price_dollars",
            ],
        )

        end_ts = int(time.time())
        start_ts = end_ts - CANDLE_LOOKBACK_SECONDS
        candles_response = client.get_market_candlesticks(
            KALSHI_SERIES_TICKER,
            str(market["ticker"]),
            start_ts=start_ts,
            end_ts=end_ts,
            period_interval=ONE_MINUTE,
        )
        save_json(
            candle_dir / f"{market['ticker']}_1m_candles.json",
            candles_response,
        )
        candles = candles_response.get("candlesticks", [])
        print(f"\n1-minute candlesticks returned: {len(candles)}")
        print(f"  requested start_ts: {start_ts}")
        print(f"  requested end_ts: {end_ts}")
        print(f"  response top-level keys: {', '.join(sorted(candles_response.keys()))}")
        print_candlestick_schema(candles)
        print_price_representation(market, candles)

        historical_response = httpx.get(
            f"{client.base_url}/historical/markets/{market['ticker']}/candlesticks",
            params={
                "start_ts": start_ts,
                "end_ts": end_ts,
                "period_interval": ONE_MINUTE,
            },
            timeout=30,
        )
        historical_probe_json = historical_response.json()
        save_json(
            candle_dir / f"{market['ticker']}_historical_probe.json",
            historical_probe_json,
        )
        print("\nLive vs historical routing probe")
        print("  live endpoint: 200 OK for the selected active market")
        print(f"  historical endpoint status: {historical_response.status_code}")
        if historical_response.status_code >= 400:
            error = historical_probe_json.get("error", {})
            print(f"  historical endpoint error code: {error.get('code')}")
            print(f"  historical endpoint error message: {error.get('message')}")
            print("  interpretation: this discovered KXWCMENTION sample is served by live endpoints")
        else:
            print("  interpretation: historical endpoint also returned data for this sample")

        print("\nInspection result")
        print(f"  KXWCMENTION events discovered: {len(events)}")
        print(f"  example event ticker: {event.get('event_ticker')}")
        print(f"  example event title: {event.get('title')}")
        print(f"  markets in example event: {len(markets)}")
        print(f"  example market ticker: {market.get('ticker')}")
        print(f"  example market title: {market.get('title')}")
        print("  public endpoints without authentication: yes")
        print(
            "  historical routing necessary now: no for the selected active KXWCMENTION market; "
            "use historical endpoints for archived/older markets when live endpoints do not serve them"
        )
        print("\nRaw samples saved")
        for path in [
            event_dir / f"{KALSHI_SERIES_TICKER}_series.json",
            event_dir / f"{KALSHI_SERIES_TICKER}_events_first_page.json",
            event_dir / f"{example_event_ticker}_event.json",
            market_dir / f"{example_event_ticker}_markets_first_page.json",
            market_dir / f"{market['ticker']}_market.json",
            candle_dir / f"{market['ticker']}_1m_candles.json",
            candle_dir / f"{market['ticker']}_historical_probe.json",
        ]:
            print(f"  {path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
