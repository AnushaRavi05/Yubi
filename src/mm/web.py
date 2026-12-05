
"""Local web dashboard backed by real simulator episodes."""

import argparse
import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from functools import lru_cache, partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from mm.paper_engine import paper_engine
from mm.config import DEFAULT_CONFIG_PATH, load_config
from mm.engine.units import ticks_to_price
from mm.simulation import StepRecord, run_episode


WEB_DIR = DEFAULT_CONFIG_PATH.parents[1] / "web"

AGENTS = {
    "V1": "skew",
    "V2": "kalman",
    "V5": "final",
}

BINANCE_BOOK_TICKER_URL = (
    "https://api.binance.com/api/v3/ticker/bookTicker?symbol=BTCUSDT"
)

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"

KLINE_INTERVALS = {"1m", "5m", "15m", "1h", "4h", "1d"}

KLINE_LIMIT = 100

HELD_OUT_SEEDS = range(1000, 1030)


class MarketDataError(ValueError):
    """Public exchange data could not be fetched or validated."""


def _serialize_step(
    step: StepRecord,
    tick_size: float,
) -> dict[str, int | float | None]:

    return {
        "step": step.step,
        "bid_price": (
            ticks_to_price(step.bid_price, tick_size)
            if step.bid_price is not None
            else None
        ),
        "bid_size": step.bid_size,
        "ask_price": (
            ticks_to_price(step.ask_price, tick_size)
            if step.ask_price is not None
            else None
        ),
        "ask_size": step.ask_size,
        "fair_value": step.fair_value * tick_size,
        "position": step.position,
    }


@lru_cache(maxsize=128)
def _episode_payload(
    method: str,
    seed: int | None = None,
) -> dict[str, object]:

    agent_name = AGENTS.get(method)

    if agent_name is None:
        raise ValueError(
            f"unknown method {method!r}; choose V1, V2, or V5"
        )

    config = load_config()

    config_changes = {
        "agent": replace(config.agent, type=agent_name)
    }

    if seed is not None:
        config_changes["seed"] = seed

    config = replace(config, **config_changes)

    result = run_episode(config)

    steps = [
        _serialize_step(step, config.instrument.tick_size)
        for step in result.steps
    ]

    evaluation_label = (
        "HELD-OUT / EVAL"
        if config.seed in HELD_OUT_SEEDS
        else "TRAINING"
    )

    return {
        "method": method,
        "agent": agent_name,
        "seed": config.seed,
        "evaluation_label": evaluation_label,
        "tick_size": config.instrument.tick_size,
        "steps": steps,
    }


def _positive_decimal(
    payload: dict[str, object],
    field: str,
) -> Decimal:

    value = payload.get(field)

    if not isinstance(value, str):
        raise MarketDataError(
            f"Binance response is missing {field}"
        )

    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise MarketDataError(
            f"Binance returned an invalid {field}"
        ) from error

    if not number.is_finite() or number <= 0:
        raise MarketDataError(
            f"Binance returned a non-positive {field}"
        )

    return number


def _serialize_market_ticker(
    payload: object,
) -> dict[str, str]:

    if (
        not isinstance(payload, dict)
        or payload.get("symbol") != "BTCUSDT"
    ):
        raise MarketDataError(
            "Binance returned an invalid BTCUSDT book ticker"
        )

    bid = _positive_decimal(payload, "bidPrice")
    bid_size = _positive_decimal(payload, "bidQty")
    ask = _positive_decimal(payload, "askPrice")
    ask_size = _positive_decimal(payload, "askQty")

    if ask <= bid:
        raise MarketDataError(
            "Binance returned a crossed or locked BTCUSDT book"
        )

    spread = ask - bid
    mid = (ask + bid) / 2

    return {
        "venue": "Binance Spot",
        "symbol": "BTCUSDT",
        "bid_price": str(bid),
        "bid_size": str(bid_size),
        "ask_price": str(ask),
        "ask_size": str(ask_size),
        "spread": str(spread),
        "mid_price": str(mid),
        "received_at": datetime.now(UTC).isoformat(
            timespec="seconds"
        ),
    }


def _fetch_market_ticker() -> dict[str, str]:

    try:
        with urlopen(
            BINANCE_BOOK_TICKER_URL,
            timeout=5,
        ) as response:

            payload = json.loads(
                response.read().decode("utf-8")
            )

    except (URLError, TimeoutError) as error:
        raise MarketDataError(
            f"Binance market-data request failed: {error}"
        ) from error

    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as error:
        raise MarketDataError(
            "Binance returned an unreadable market-data response"
        ) from error

    return _serialize_market_ticker(payload)


def _kline_decimal(
    value: object,
    field: str,
    allow_zero: bool = False,
) -> Decimal:

    if not isinstance(value, str):
        raise MarketDataError(
            f"Binance returned an invalid candle {field}"
        )

    try:
        number = Decimal(value)
    except InvalidOperation as error:
        raise MarketDataError(
            f"Binance returned an invalid candle {field}"
        ) from error

    if (
        not number.is_finite()
        or number < 0
        or (number == 0 and not allow_zero)
    ):
        raise MarketDataError(
            f"Binance returned a non-positive candle {field}"
        )

    return number


def _serialize_klines(
    payload: object,
    interval: str,
) -> dict[str, object]:

    if interval not in KLINE_INTERVALS:
        raise ValueError(
            f"unsupported interval {interval!r}"
        )

    if not isinstance(payload, list) or not payload:
        raise MarketDataError(
            "Binance returned no BTCUSDT candles"
        )

    now_ms = int(datetime.now(UTC).timestamp() * 1000)

    candles: list[dict[str, int | str | bool]] = []

    previous_open_time = -1

    for row in payload:

        if (
            not isinstance(row, list)
            or len(row) < 8
            or type(row[0]) is not int
            or type(row[6]) is not int
        ):
            raise MarketDataError(
                "Binance returned an invalid BTCUSDT candle"
            )

        open_time = row[0]
        close_time = row[6]

        if (
            open_time <= previous_open_time
            or close_time < open_time
        ):
            raise MarketDataError(
                "Binance returned candles in an invalid order"
            )

        previous_open_time = open_time

        open_price = _kline_decimal(row[1], "open")
        high_price = _kline_decimal(row[2], "high")
        low_price = _kline_decimal(row[3], "low")
        close_price = _kline_decimal(row[4], "close")
        volume = _kline_decimal(
            row[5],
            "volume",
            allow_zero=True,
        )

        if (
            high_price < max(
                open_price,
                low_price,
                close_price,
            )
            or low_price > min(open_price, close_price)
        ):
            raise MarketDataError(
                "Binance returned inconsistent candle prices"
            )

        candles.append({
            "open_time": open_time,
            "close_time": close_time,
            "open": str(open_price),
            "high": str(high_price),
            "low": str(low_price),
            "close": str(close_price),
            "volume": str(volume),
            "closed": close_time < now_ms,
        })

    return {
        "venue": "Binance Spot",
        "symbol": "BTCUSDT",
        "interval": interval,
        "candles": candles,
        "received_at": datetime.now(UTC).isoformat(),
    }


def _fetch_klines(
    interval: str,
) -> dict[str, object]:

    if interval not in KLINE_INTERVALS:
        raise ValueError(
            f"unsupported interval {interval!r}"
        )

    url = (
        f"{BINANCE_KLINES_URL}"
        f"?symbol=BTCUSDT&interval={interval}"
        f"&limit={KLINE_LIMIT}"
    )

    try:
        with urlopen(url, timeout=5) as response:
            payload = json.loads(
                response.read().decode("utf-8")
            )

    except (URLError, TimeoutError) as error:
        raise MarketDataError(
            f"Binance candle request failed: {error}"
        ) from error

    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as error:
        raise MarketDataError(
            "Binance returned unreadable candle data"
        ) from error

    return _serialize_klines(payload, interval)


def _fetch_live_quote_payload() -> dict:

    url = (
        "https://data-api.binance.vision/api/v3/depth"
        "?symbol=BTCUSDT&limit=5"
    )

    request = Request(
        url,
        headers={
            "User-Agent": "Yubi-Market-Making-Agent"
        },
    )

    with urlopen(request, timeout=5) as response:
        book = json.loads(
            response.read().decode("utf-8")
        )

    bids = [
        (float(price), float(qty))
        for price, qty in book["bids"]
    ]

    asks = [
        (float(price), float(qty))
        for price, qty in book["asks"]
    ]

    if not bids or not asks:
        raise ValueError(
            "Binance returned an empty order book"
        )

    best_bid, best_bid_qty = bids[0]
    best_ask, best_ask_qty = asks[0]

    if best_bid <= 0 or best_ask <= best_bid:
        raise ValueError(
            "Invalid live bid/ask prices"
        )

    mid = (best_bid + best_ask) / 2
    spread = best_ask - best_bid

    total_qty = best_bid_qty + best_ask_qty

    imbalance = (
        (best_bid_qty - best_ask_qty) / total_qty
        if total_qty > 0
        else 0.0
    )

    microprice = (
        best_ask * best_bid_qty
        + best_bid * best_ask_qty
    ) / total_qty if total_qty > 0 else mid

    half_spread = spread / 2

    quote_bid = microprice - half_spread
    quote_ask = microprice + half_spread

    if microprice > mid:
        action = "BUY LEAN"
    elif microprice < mid:
        action = "SELL LEAN"
    else:
        action = "HOLD"

    return {
        "symbol": "BTCUSDT",
        "source": "Binance public order book",
        "timestamp": datetime.now(UTC).isoformat(),
        "best_bid": best_bid,
        "best_bid_qty": best_bid_qty,
        "best_ask": best_ask,
        "best_ask_qty": best_ask_qty,
        "mid_price": mid,
        "spread": spread,
        "imbalance": imbalance,
        "microprice": microprice,
        "recommended_bid": quote_bid,
        "recommended_ask": quote_ask,
        "action": action,
        "execution_mode": "PAPER_ONLY",
    }


class DashboardHandler(SimpleHTTPRequestHandler):

    def do_GET(self) -> None:

        parsed = urlsplit(self.path)

        if parsed.path == "/api/paper/status":
            self._send_json(
                200,
                paper_engine.status(),
            )
            return

        if parsed.path == "/api/live-quote":

            try:
                live_payload = _fetch_live_quote_payload()

            except (
                ValueError,
                URLError,
                TimeoutError,
                json.JSONDecodeError,
            ) as error:

                self._send_json(
                    502,
                    {"error": str(error)},
                )
                return

            self._send_json(200, live_payload)
            return

        if parsed.path == "/api/market":

            try:
                market_payload = _fetch_market_ticker()

            except MarketDataError as error:

                self._send_json(
                    502,
                    {"error": str(error)},
                )
                return

            self._send_json(200, market_payload)
            return

        if parsed.path == "/api/klines":

            interval = parse_qs(
                parsed.query
            ).get("interval", ["1m"])[0]

            try:
                candle_payload = _fetch_klines(interval)

            except MarketDataError as error:
                self._send_json(
                    502,
                    {"error": str(error)},
                )
                return

            except ValueError as error:
                self._send_json(
                    400,
                    {"error": str(error)},
                )
                return

            self._send_json(200, candle_payload)
            return

        if parsed.path != "/api/episode":
            self.path = parsed.path
            super().do_GET()
            return

        params = parse_qs(parsed.query)

        method = params.get("method", ["V5"])[0]
        seed_text = params.get("seed", [None])[0]

        try:

            seed = (
                int(seed_text)
                if seed_text is not None
                else None
            )

            if seed is not None and seed < 0:
                raise ValueError(
                    "seed must be a non-negative integer"
                )

            episode_payload = _episode_payload(
                method,
                seed,
            )

        except ValueError as error:

            self._send_json(
                400,
                {"error": str(error)},
            )
            return

        self._send_json(200, episode_payload)

    def do_POST(self) -> None:

        parsed = urlsplit(self.path)

        if parsed.path == "/api/paper/start":

            result = paper_engine.start()

            self._send_json(200, result)
            return

        if parsed.path == "/api/paper/stop":

            result = paper_engine.stop()

            self._send_json(200, result)
            return

        self._send_json(
            404,
            {"error": "Unknown endpoint"},
        )

    def _send_json(
        self,
        status: int,
        payload: Mapping[str, object],
    ) -> None:

        body = json.dumps(payload).encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8",
        )

        self.send_header(
            "Content-Length",
            str(len(body)),
        )

        self.send_header(
            "Cache-Control",
            "no-store",
        )

        self.end_headers()

        self.wfile.write(body)


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Serve the simulator-backed market dashboard."
    )

    parser.add_argument(
        "--host",
        default="127.0.0.1",
    )

    args = parser.parse_args()

    handler = partial(
        DashboardHandler,
        directory=str(WEB_DIR),
    )

    server = ThreadingHTTPServer(
        (args.host,4713),
        handler,
    )

    print("Dashboard: http://127.0.0.1:4713")
    print("Execution mode: PAPER ONLY")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard server stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
