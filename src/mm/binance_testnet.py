
"""Binance Spot Testnet REST client.

This client is permanently restricted to the Binance Spot Testnet.
It does not connect to Binance production.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from decimal import Decimal
from urllib.parse import urlencode

import requests

from mm.testnet_config import (
    BINANCE_TESTNET_BASE_URL,
    TRADING_SYMBOL,
    TestnetSettings,
)


class BinanceTestnetError(RuntimeError):
    """Raised when a Testnet request or safety check fails."""


class BinanceTestnetClient:
    def __init__(self, settings: TestnetSettings) -> None:
        self.settings = settings

        # Fixed Testnet endpoint. Do not change this to production.
        self.base_url = BINANCE_TESTNET_BASE_URL

        if self.base_url != "https://testnet.binance.vision":
            raise BinanceTestnetError(
                "Unsafe Binance endpoint: Testnet URL required"
            )

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Yubi-Market-Maker-Testnet/1.0"
        })

    def _url(self, path: str) -> str:
        if not path.startswith("/api/v3/"):
            raise BinanceTestnetError(
                "Unsupported API endpoint"
            )

        return self.base_url + path

    def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        signed: bool = False,
    ) -> dict | list:
        payload = dict(params or {})
        headers = {}

        if signed:
            self.settings.require_credentials()

            payload["timestamp"] = int(time.time() * 1000)
            payload["recvWindow"] = 5000

            query = urlencode(payload)

            signature = hmac.new(
                self.settings.api_secret.encode("utf-8"),
                query.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()

            payload["signature"] = signature
            headers["X-MBX-APIKEY"] = self.settings.api_key

        try:
            response = self.session.request(
                method=method.upper(),
                url=self._url(path),
                params=payload,
                headers=headers,
                timeout=10,
            )

            response.raise_for_status()
            return response.json()

        except requests.RequestException as exc:
            raise BinanceTestnetError(
                f"Binance Testnet request failed: {exc}"
            ) from exc

        except ValueError as exc:
            raise BinanceTestnetError(
                "Binance returned invalid JSON"
            ) from exc

    # ---------------------------------------------------------
    # Public market-data endpoints
    # ---------------------------------------------------------

    def ping(self) -> dict:
        return self._request(
            "GET",
            "/api/v3/ping",
        )

    def server_time(self) -> dict:
        return self._request(
            "GET",
            "/api/v3/time",
        )

    def market_ticker(self) -> dict:
        return self._request(
            "GET",
            "/api/v3/ticker/bookTicker",
            {
                "symbol": TRADING_SYMBOL,
            },
        )

    def exchange_info(self) -> dict:
        return self._request(
            "GET",
            "/api/v3/exchangeInfo",
            {
                "symbol": TRADING_SYMBOL,
            },
        )

    # ---------------------------------------------------------
    # Signed account and order endpoints
    # ---------------------------------------------------------

    def account(self) -> dict:
        return self._request(
            "GET",
            "/api/v3/account",
            signed=True,
        )

    def open_orders(self) -> list:
        return self._request(
            "GET",
            "/api/v3/openOrders",
            {
                "symbol": TRADING_SYMBOL,
            },
            signed=True,
        )

    def get_order(self, client_order_id: str) -> dict:
        return self._request(
            "GET",
            "/api/v3/order",
            {
                "symbol": TRADING_SYMBOL,
                "origClientOrderId": client_order_id,
            },
            signed=True,
        )

    def cancel_order(self, order_id: int) -> dict:
        return self._request(
            "DELETE",
            "/api/v3/order",
            {
                "symbol": TRADING_SYMBOL,
                "orderId": order_id,
            },
            signed=True,
        )

    # ---------------------------------------------------------
    # Limit-order submission
    # ---------------------------------------------------------

    def place_limit_order(
        self,
        side: str,
        price: Decimal,
        quantity: Decimal,
        client_order_id: str,
    ) -> dict:
        """Submit a GTC limit order to Binance Spot Testnet."""

        # Fail closed before sending any request.
        if not self.settings.can_submit_orders:
            raise BinanceTestnetError(
                "Order blocked: trading disabled, emergency stop active, "
                "or API credentials missing"
            )

        if side not in {"BUY", "SELL"}:
            raise BinanceTestnetError(
                "Side must be BUY or SELL"
            )

        if not client_order_id:
            raise BinanceTestnetError(
                "Client order ID is required"
            )

        if len(client_order_id) > 36:
            raise BinanceTestnetError(
                "Client order ID must not exceed 36 characters"
            )

        if price <= 0 or quantity <= 0:
            raise BinanceTestnetError(
                "Price and quantity must be positive"
            )

        return self._request(
            "POST",
            "/api/v3/order",
            {
                "symbol": TRADING_SYMBOL,
                "side": side,
                "type": "LIMIT",
                "timeInForce": "GTC",
                "price": format(price, "f"),
                "quantity": format(quantity, "f"),
                "newClientOrderId": client_order_id,
            },
            signed=True,
        )

    # ---------------------------------------------------------
    # Exchange trading filters
    # ---------------------------------------------------------

    def exchange_filters(self) -> dict[str, Decimal]:
        info = self.exchange_info()

        symbols = info.get("symbols", [])

        if not symbols:
            raise BinanceTestnetError(
                f"No exchange information for {TRADING_SYMBOL}"
            )

        symbol_info = symbols[0]

        filters = {
            item["filterType"]: item
            for item in symbol_info.get("filters", [])
        }

        price_filter = filters.get("PRICE_FILTER")
        lot_filter = filters.get("LOT_SIZE")

        notional_filter = (
            filters.get("NOTIONAL")
            or filters.get("MIN_NOTIONAL")
        )

        if (
            not price_filter
            or not lot_filter
            or not notional_filter
        ):
            raise BinanceTestnetError(
                "Required exchange filters are missing"
            )

        min_notional = notional_filter.get(
            "minNotional",
            notional_filter.get("notional"),
        )

        if min_notional is None:
            raise BinanceTestnetError(
                "Exchange minimum notional is unavailable"
            )

        return {
            "tick_size": Decimal(
                price_filter["tickSize"]
            ),
            "step_size": Decimal(
                lot_filter["stepSize"]
            ),
            "min_qty": Decimal(
                lot_filter["minQty"]
            ),
            "min_notional": Decimal(
                min_notional
            ),
        }
