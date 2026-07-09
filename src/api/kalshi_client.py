from __future__ import annotations

from typing import Any

import httpx

from config.settings import KALSHI_BASE_URL


class KalshiClientError(RuntimeError):
    """Raised when Kalshi market-data requests fail."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        method: str | None = None,
        path: str | None = None,
        ticker: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.method = method
        self.path = path
        self.ticker = ticker
        super().__init__(message)


KalshiApiError = KalshiClientError


class KalshiClient:
    def __init__(
        self,
        base_url: str = KALSHI_BASE_URL,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(timeout=timeout, transport=transport)

    def close(self) -> None:
        self._client.close()

    @property
    def is_closed(self) -> bool:
        return self._client.is_closed

    def __enter__(self) -> "KalshiClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        ticker: str | None = None,
    ) -> dict[str, Any]:
        normalized_path = f"/{path.lstrip('/')}"
        try:
            response = self._client.request(
                method, f"{self.base_url}{normalized_path}", params=params
            )
        except httpx.RequestError as exc:
            detail = (
                f"{method} {normalized_path} failed with network error: {exc}"
            )
            if ticker:
                detail = f"{detail} (ticker={ticker})"
            raise KalshiClientError(
                detail, method=method, path=normalized_path, ticker=ticker
            ) from exc

        if response.status_code >= 400:
            detail = (
                f"{method} {normalized_path} failed with HTTP {response.status_code}: "
                f"{response.text}"
            )
            if ticker:
                detail = f"{detail} (ticker={ticker})"
            raise KalshiApiError(
                detail,
                status_code=response.status_code,
                method=method,
                path=normalized_path,
                ticker=ticker,
            )
        return response.json()

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._request_json("GET", path, params=params)

    def _get_paginated(
        self,
        path: str,
        *,
        item_key: str,
        params: dict[str, Any],
        ticker: str | None = None,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        cursor = ""
        seen_cursors: set[str] = set()

        while True:
            page_params = dict(params)
            if cursor:
                page_params["cursor"] = cursor

            page = self._request_json("GET", path, params=page_params, ticker=ticker)
            page_items = page.get(item_key, [])
            if not isinstance(page_items, list):
                raise KalshiClientError(
                    f"GET {path} returned invalid {item_key} payload",
                    method="GET",
                    path=path,
                    ticker=ticker,
                )
            items.extend(page_items)

            next_cursor = page.get("cursor") or ""
            if not next_cursor:
                return items
            if next_cursor in seen_cursors:
                raise KalshiClientError(
                    f"GET {path} returned repeated cursor {next_cursor!r}",
                    method="GET",
                    path=path,
                    ticker=ticker,
                )
            seen_cursors.add(next_cursor)
            cursor = next_cursor

    def exchange_status(self) -> dict[str, Any]:
        return self.get_json("/exchange/status")

    def get_historical_cutoff_timestamps(self) -> dict[str, Any]:
        return self._request_json("GET", "/historical/cutoff")

    def get_series(self, series_ticker: str) -> dict[str, Any]:
        return self._request_json("GET", f"/series/{series_ticker}", ticker=series_ticker)

    def list_events(self, series_ticker: str, limit: int = 200) -> list[dict[str, Any]]:
        return self._get_paginated(
            "/events",
            item_key="events",
            params={"series_ticker": series_ticker, "limit": limit},
            ticker=series_ticker,
        )

    def get_event(
        self, event_ticker: str, *, with_nested_markets: bool = False
    ) -> dict[str, Any]:
        params = {"with_nested_markets": "true"} if with_nested_markets else None
        return self._request_json(
            "GET", f"/events/{event_ticker}", params=params, ticker=event_ticker
        )

    def list_markets(self, event_ticker: str, limit: int = 200) -> list[dict[str, Any]]:
        return self._get_paginated(
            "/markets",
            item_key="markets",
            params={"event_ticker": event_ticker, "limit": limit},
            ticker=event_ticker,
        )

    def get_market(self, market_ticker: str) -> dict[str, Any]:
        return self._request_json("GET", f"/markets/{market_ticker}", ticker=market_ticker)

    def get_market_candlesticks(
        self,
        series_ticker: str,
        market_ticker: str,
        start_ts: int,
        end_ts: int,
        period_interval: int = 1,
    ) -> dict[str, Any]:
        return self._request_json(
            "GET",
            f"/series/{series_ticker}/markets/{market_ticker}/candlesticks",
            params={
                "start_ts": start_ts,
                "end_ts": end_ts,
                "period_interval": period_interval,
            },
            ticker=market_ticker,
        )

    def get_historical_market_candlesticks(
        self,
        market_ticker: str,
        start_ts: int,
        end_ts: int,
        period_interval: int = 1,
    ) -> dict[str, Any]:
        return self._request_json(
            "GET",
            f"/historical/markets/{market_ticker}/candlesticks",
            params={
                "start_ts": start_ts,
                "end_ts": end_ts,
                "period_interval": period_interval,
            },
            ticker=market_ticker,
        )
