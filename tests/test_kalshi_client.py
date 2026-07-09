from __future__ import annotations

import json

import httpx
import pytest

from src.api.kalshi_client import KalshiClient, KalshiClientError


BASE_URL = "https://example.test/trade-api/v2"


def json_response(payload: dict, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code,
        headers={"content-type": "application/json"},
        content=json.dumps(payload).encode("utf-8"),
    )


def make_client(handler) -> KalshiClient:
    return KalshiClient(base_url=BASE_URL, transport=httpx.MockTransport(handler))


def test_get_series_returns_series_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/trade-api/v2/series/KXWCMENTION"
        return json_response({"series": {"ticker": "KXWCMENTION"}})

    with make_client(handler) as client:
        assert client.get_series("KXWCMENTION") == {
            "series": {"ticker": "KXWCMENTION"}
        }


def test_get_event_returns_event_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/trade-api/v2/events/KXWCMENTION-26JUL09FRAMAR"
        return json_response(
            {"event": {"event_ticker": "KXWCMENTION-26JUL09FRAMAR"}}
        )

    with make_client(handler) as client:
        assert client.get_event("KXWCMENTION-26JUL09FRAMAR") == {
            "event": {"event_ticker": "KXWCMENTION-26JUL09FRAMAR"}
        }


def test_get_event_can_request_nested_markets() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/trade-api/v2/events/KXWCMENTION-26JUL09FRAMAR"
        assert request.url.params["with_nested_markets"] == "true"
        return json_response({"event": {"markets": [{"ticker": "M1"}]}})

    with make_client(handler) as client:
        assert client.get_event(
            "KXWCMENTION-26JUL09FRAMAR", with_nested_markets=True
        ) == {"event": {"markets": [{"ticker": "M1"}]}}


def test_event_pagination_combines_multiple_pages() -> None:
    seen_queries: list[httpx.QueryParams] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_queries.append(request.url.params)
        assert request.url.path == "/trade-api/v2/events"
        if "cursor" not in request.url.params:
            return json_response(
                {
                    "cursor": "next-page",
                    "events": [{"event_ticker": "EVENT1"}],
                }
            )
        assert request.url.params["cursor"] == "next-page"
        return json_response({"cursor": "", "events": [{"event_ticker": "EVENT2"}]})

    with make_client(handler) as client:
        events = client.list_events("KXWCMENTION", limit=1)

    assert events == [{"event_ticker": "EVENT1"}, {"event_ticker": "EVENT2"}]
    assert seen_queries[0]["series_ticker"] == "KXWCMENTION"
    assert seen_queries[0]["limit"] == "1"
    assert seen_queries[1]["cursor"] == "next-page"


def test_market_pagination_combines_multiple_pages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/trade-api/v2/markets"
        assert request.url.params["event_ticker"] == "KXWCMENTION-26JUL09FRAMAR"
        if "cursor" not in request.url.params:
            return json_response(
                {"cursor": "cursor-2", "markets": [{"ticker": "MARKET1"}]}
            )
        return json_response({"cursor": "", "markets": [{"ticker": "MARKET2"}]})

    with make_client(handler) as client:
        markets = client.list_markets("KXWCMENTION-26JUL09FRAMAR", limit=1)

    assert markets == [{"ticker": "MARKET1"}, {"ticker": "MARKET2"}]


def test_pagination_stops_when_cursor_is_empty() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return json_response({"cursor": "", "events": [{"event_ticker": "ONLY"}]})

    with make_client(handler) as client:
        events = client.list_events("KXWCMENTION")

    assert calls == 1
    assert events == [{"event_ticker": "ONLY"}]


def test_repeated_cursor_protection_raises_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"cursor": "same-cursor", "events": []})

    with make_client(handler) as client:
        with pytest.raises(KalshiClientError, match="repeated cursor") as exc_info:
            client.list_events("KXWCMENTION")

    assert exc_info.value.method == "GET"
    assert exc_info.value.path == "/events"
    assert exc_info.value.ticker == "KXWCMENTION"


def test_http_error_response_raises_useful_client_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"error": {"message": "not found"}}, status_code=404)

    with make_client(handler) as client:
        with pytest.raises(KalshiClientError) as exc_info:
            client.get_market("BAD-TICKER")

    error = exc_info.value
    assert error.status_code == 404
    assert error.method == "GET"
    assert error.path == "/markets/BAD-TICKER"
    assert error.ticker == "BAD-TICKER"
    assert "HTTP 404" in str(error)
    assert "BAD-TICKER" in str(error)


def test_candlestick_parameters_are_sent_correctly() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert (
            request.url.path
            == "/trade-api/v2/series/KXWCMENTION/markets/MARKET1/candlesticks"
        )
        assert request.url.params["start_ts"] == "1783375860"
        assert request.url.params["end_ts"] == "1783379460"
        assert request.url.params["period_interval"] == "1"
        return json_response(
            {
                "ticker": "MARKET1",
                "candlesticks": [{"end_period_ts": 1783375860}],
            }
        )

    with make_client(handler) as client:
        candles = client.get_market_candlesticks(
            "KXWCMENTION",
            "MARKET1",
            start_ts=1783375860,
            end_ts=1783379460,
            period_interval=1,
        )

    assert candles["ticker"] == "MARKET1"


def test_context_manager_closes_client() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"series": {"ticker": "KXWCMENTION"}})

    client = make_client(handler)
    assert client.is_closed is False
    with client:
        client.get_series("KXWCMENTION")
    assert client.is_closed is True
