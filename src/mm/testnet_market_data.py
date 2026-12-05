"""Read-only Binance Spot Testnet market-data client.

Only GET endpoints are exposed. This module intentionally has no account or order methods.
"""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from mm.testnet_config import BINANCE_TESTNET_BASE_URL, TRADING_SYMBOL


class ReadOnlyMarketDataError(RuntimeError):
    """Raised when public Testnet market data cannot be read safely."""


class ReadOnlyTestnetMarketData:
    """Minimal GET-only client pinned to Binance Spot Testnet."""

    def __init__(self, timeout: float = 10.0) -> None:
        if BINANCE_TESTNET_BASE_URL != "https://testnet.binance.vision":
            raise ReadOnlyMarketDataError("Unsafe endpoint: Binance Spot Testnet is required")
        if timeout <= 0:
            raise ValueError("Timeout must be positive")
        self._base_url = BINANCE_TESTNET_BASE_URL
        self._timeout = timeout

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict:
        if path not in {"/api/v3/ping", "/api/v3/exchangeInfo", "/api/v3/ticker/bookTicker"}:
            raise ReadOnlyMarketDataError("Unsupported read-only market-data endpoint")
        query = f"?{urlencode(params)}" if params else ""
        request = Request(
            self._base_url + path + query,
            headers={"User-Agent": "Yubi-Market-Maker-ReadOnly/1.0"},
            method="GET",
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (OSError, URLError, TimeoutError) as exc:
            raise ReadOnlyMarketDataError(f"Testnet public request failed: {exc}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ReadOnlyMarketDataError("Testnet returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise ReadOnlyMarketDataError("Unexpected Testnet response shape")
        return payload

    def ping(self) -> dict:
        return self._get("/api/v3/ping")

    def market_ticker(self) -> dict:
        return self._get("/api/v3/ticker/bookTicker", {"symbol": TRADING_SYMBOL})

    def exchange_filters(self) -> dict[str, Decimal]:
        info = self._get("/api/v3/exchangeInfo", {"symbol": TRADING_SYMBOL})
        symbols = info.get("symbols", [])
        if not symbols or not isinstance(symbols[0], dict):
            raise ReadOnlyMarketDataError(f"No exchange information for {TRADING_SYMBOL}")

        filters = {
            item["filterType"]: item
            for item in symbols[0].get("filters", [])
            if isinstance(item, dict) and "filterType" in item
        }
        price_filter = filters.get("PRICE_FILTER")
        lot_filter = filters.get("LOT_SIZE")
        notional_filter = filters.get("NOTIONAL") or filters.get("MIN_NOTIONAL")
        if not price_filter or not lot_filter or not notional_filter:
            raise ReadOnlyMarketDataError("Required exchange filters are missing")

        min_notional = notional_filter.get(
            "minNotional", notional_filter.get("notional")
        )
        if min_notional is None:
            raise ReadOnlyMarketDataError("Exchange minimum notional is unavailable")

        try:
            return {
                "tick_size": Decimal(price_filter["tickSize"]),
                "step_size": Decimal(lot_filter["stepSize"]),
                "min_qty": Decimal(lot_filter["minQty"]),
                "min_notional": Decimal(min_notional),
            }
        except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
            raise ReadOnlyMarketDataError("Exchange filters contain invalid values") from exc
