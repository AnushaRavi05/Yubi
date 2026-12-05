"""V5 paper execution loop using public Binance Spot Testnet market data only.

This module deliberately has no path to place, amend, or cancel exchange orders. It keeps
virtual quotes in memory and uses a clearly-labelled top-of-book touch-through fill proxy.
That proxy does not model queue priority, hidden liquidity, latency, or market impact.
"""

from __future__ import annotations

import argparse
import json
import signal
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any

from mm.agent.interface import Observation, OwnFill, Quote
from mm.agent.registry import make_agent
from mm.config import SimConfig, load_config
from mm.engine import Account, Fill
from mm.risk.gate import apply_gate
from mm.testnet_config import TRADING_SYMBOL
from mm.testnet_market_data import ReadOnlyTestnetMarketData
from mm.types import Side

PAPER_OWNER = "paper_agent"
EXTERNAL_OWNER = "market_taker"
DEFAULT_BTC_PER_SIM_LOT = Decimal("0.00002")
DEFAULT_PAPER_FEE_RATE = Decimal("0.001")
MAX_ORDER_NOTIONAL_USDT = Decimal("25")
MAX_POSITION_BTC = Decimal("0.001")
MAX_DAILY_LOSS_USDT = Decimal("5")


@dataclass
class PaperOrder:
    """An in-memory quote. `size_lots` uses the simulator's integer lot unit."""

    order_id: int
    side: Side
    price_ticks: int
    size_lots: int
    quantity_btc: Decimal
    status: str = "PAPER_RESTING"


class PaperController:
    """Run V5 quotes against a public top-of-book feed without exchange order submission."""

    def __init__(
        self,
        config: SimConfig,
        filters: dict[str, Decimal],
        *,
        btc_per_sim_lot: Decimal = DEFAULT_BTC_PER_SIM_LOT,
        fee_rate: Decimal = DEFAULT_PAPER_FEE_RATE,
        agent: Any | None = None,
    ) -> None:
        if btc_per_sim_lot <= 0:
            raise ValueError("BTC per simulation lot must be positive")
        if fee_rate < 0:
            raise ValueError("Paper fee rate cannot be negative")

        self.config = config
        self.filters = filters
        self.tick_size = filters["tick_size"]
        self.btc_per_sim_lot = btc_per_sim_lot
        self.fee_rate = fee_rate
        self.agent = agent or make_agent(config)
        self.account = Account(fee_per_lot=config.engine.fee_per_lot)
        self.step_number = 0
        self.next_order_id = 1
        self.resting_bid: PaperOrder | None = None
        self.resting_ask: PaperOrder | None = None
        self.total_fees_usdt = Decimal("0")
        self.stopped_for_loss = False

        expected_tick = Decimal(str(config.instrument.tick_size))
        if self.tick_size != expected_tick:
            raise ValueError(
                f"Tick-size mismatch: strategy={expected_tick}, exchange={self.tick_size}"
            )
        for key in ("tick_size", "step_size", "min_qty", "min_notional"):
            value = filters[key]
            if not value.is_finite() or value <= 0:
                raise ValueError(f"Exchange filter {key} must be finite and positive")

        max_position_lots = int(
            (MAX_POSITION_BTC / self.btc_per_sim_lot).to_integral_value(
                rounding=ROUND_FLOOR
            )
        )
        self.position_limit_lots = min(config.risk.position_limit, max_position_lots)

    def step(self, market: dict[str, Any]) -> dict[str, Any]:
        """Process one bookTicker snapshot, update virtual orders, and return a JSON-safe row."""
        best_bid = self._decimal(market.get("bidPrice"), "best bid")
        best_ask = self._decimal(market.get("askPrice"), "best ask")
        bid_qty = self._decimal(market.get("bidQty", "0"), "best bid quantity")
        ask_qty = self._decimal(market.get("askQty", "0"), "best ask quantity")
        if best_bid <= 0 or best_ask <= best_bid:
            raise ValueError("Invalid or crossed BTCUSDT top of book")
        if bid_qty < 0 or ask_qty < 0:
            raise ValueError("Displayed book quantities cannot be negative")

        mid = (best_bid + best_ask) / Decimal("2")
        mid_ticks = int((mid / self.tick_size).to_integral_value(rounding=ROUND_HALF_UP))
        posted_bid = self.resting_bid.price_ticks if self.resting_bid else None
        posted_ask = self.resting_ask.price_ticks if self.resting_ask else None

        fills, fill_events = self._process_touch_through(best_bid, best_ask)
        observation = Observation(
            step=self.step_number,
            position=self.account.position,
            cash=self.account.cash,
            own_fills=tuple(fills),
            last_step_trades=(),
            # Binance bookTicker has no last-trade field; midpoint is explicitly a proxy.
            last_trade_price=mid_ticks,
            posted_bid=posted_bid,
            posted_ask=posted_ask,
        )
        quote = self.agent.quote(observation)
        gated = apply_gate(
            quote,
            self.account.position,
            mid_ticks,
            self.config.risk,
        ).quote

        # Cancel any unfilled virtual orders before posting the refreshed quote.
        cancel_events = self._cancel_resting()
        quote_events, new_bid, new_ask = self._create_quotes(gated, best_bid, best_ask)
        self.resting_bid = new_bid
        self.resting_ask = new_ask

        gross_marked_pnl = (
            Decimal(str(self.account.mark_to(mid_ticks)))
            * self.tick_size
            * self.btc_per_sim_lot
        )
        net_marked_pnl = gross_marked_pnl - self.total_fees_usdt
        if net_marked_pnl <= -MAX_DAILY_LOSS_USDT:
            self.stopped_for_loss = True
            cancel_events.extend(self._cancel_resting())

        row = {
            "timestamp": datetime.now(UTC).isoformat(),
            "step": self.step_number,
            "symbol": TRADING_SYMBOL,
            "mode": "PAPER_ONLY_READ_ONLY",
            "strategy": self.config.agent.type,
            "best_bid": str(best_bid),
            "best_ask": str(best_ask),
            "midpoint_reference_proxy": str(mid),
            "fair_value_ticks": round(quote.fair_value, 6),
            "half_spread_ticks": getattr(self.agent, "half_spread", None),
            "position_lots": self.account.position,
            "position_btc": str(self.account.position * self.btc_per_sim_lot),
            "gross_marked_pnl_usdt": str(gross_marked_pnl),
            "assumed_fees_usdt": str(self.total_fees_usdt),
            "net_marked_pnl_usdt": str(net_marked_pnl),
            "fill_model": "top_of_book_touch_through_proxy_no_queue_priority",
            "fills": fill_events,
            "cancellations": cancel_events,
            "quotes": quote_events,
            "risk_stop": self.stopped_for_loss,
            "exchange_order_submission": "DISABLED",
        }
        self.step_number += 1
        return row

    def _process_touch_through(
        self, best_bid: Decimal, best_ask: Decimal
    ) -> tuple[list[OwnFill], list[dict[str, Any]]]:
        fills: list[OwnFill] = []
        events: list[dict[str, Any]] = []
        for attr in ("resting_bid", "resting_ask"):
            order = getattr(self, attr)
            if order is None:
                continue
            order_price = Decimal(order.price_ticks) * self.tick_size
            crossed = (
                best_ask <= order_price
                if order.side is Side.BUY
                else best_bid >= order_price
            )
            if not crossed:
                continue
            if order.side is Side.SELL and order.size_lots > self.account.position:
                order.status = "PAPER_CANCELLED_INSUFFICIENT_INVENTORY"
                events.append({"order_id": order.order_id, "status": order.status})
                setattr(self, attr, None)
                continue

            fill = Fill(
                taker_owner=EXTERNAL_OWNER,
                maker_owner=PAPER_OWNER,
                maker_order_id=order.order_id,
                taker_side=order.side.opposite,
                price=order.price_ticks,
                size=order.size_lots,
                taker_tag="top_of_book_touch_through_proxy",
            )
            self.account.apply_fill(fill, as_owner=PAPER_OWNER)
            fills.append(OwnFill(order.side, order.price_ticks, order.size_lots))
            fee = (
                Decimal(order.price_ticks)
                * self.tick_size
                * order.quantity_btc
                * self.fee_rate
            )
            self.total_fees_usdt += fee
            order.status = "PAPER_FILLED"
            events.append(
                {
                    "order_id": order.order_id,
                    "side": order.side.value.upper(),
                    "price": str(order_price),
                    "quantity_btc": str(order.quantity_btc),
                    "assumed_fee_usdt": str(fee),
                    "status": order.status,
                    "fill_assumption": "full fill on top-of-book touch-through; not queue-aware",
                }
            )
            setattr(self, attr, None)
        return fills, events

    def _cancel_resting(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for attr in ("resting_bid", "resting_ask"):
            order = getattr(self, attr)
            if order is not None:
                order.status = "PAPER_CANCELLED_REPLACED"
                events.append({"order_id": order.order_id, "status": order.status})
                setattr(self, attr, None)
        return events

    def _create_quotes(
        self, quote: Quote, best_bid: Decimal, best_ask: Decimal
    ) -> tuple[list[dict[str, Any]], PaperOrder | None, PaperOrder | None]:
        events: list[dict[str, Any]] = []
        bid_order: PaperOrder | None = None
        ask_order: PaperOrder | None = None
        if self.stopped_for_loss:
            return [{"status": "BLOCKED_DAILY_LOSS_LIMIT"}], None, None

        if quote.bid_price is not None and quote.bid_size > 0:
            allowed = min(
                quote.bid_size,
                self.config.risk.max_order_size,
                max(self.position_limit_lots - self.account.position, 0),
            )
            if allowed > 0:
                bid_order = self._make_order(
                    Side.BUY, quote.bid_price, allowed, best_bid, best_ask, events
                )

        # Binance Spot cash account: never simulate a naked short sale.
        if quote.ask_price is not None and quote.ask_size > 0:
            allowed = min(
                quote.ask_size,
                self.config.risk.max_order_size,
                max(self.account.position, 0),
            )
            if allowed > 0:
                ask_order = self._make_order(
                    Side.SELL, quote.ask_price, allowed, best_bid, best_ask, events
                )
        return events, bid_order, ask_order

    def _make_order(
        self,
        side: Side,
        price_ticks: int,
        size_lots: int,
        best_bid: Decimal,
        best_ask: Decimal,
        events: list[dict[str, Any]],
    ) -> PaperOrder | None:
        price = Decimal(price_ticks) * self.tick_size
        if price <= 0:
            events.append({"side": side.value.upper(), "status": "BLOCKED_NONPOSITIVE_PRICE"})
            return None
        if (side is Side.BUY and price >= best_ask) or (
            side is Side.SELL and price <= best_bid
        ):
            events.append({"side": side.value.upper(), "status": "BLOCKED_NOT_PASSIVE"})
            return None

        raw_quantity = Decimal(size_lots) * self.btc_per_sim_lot
        step = self.filters["step_size"]
        quantity = (raw_quantity / step).to_integral_value(rounding=ROUND_FLOOR) * step
        if quantity != raw_quantity:
            events.append({"side": side.value.upper(), "status": "BLOCKED_LOT_STEP_MISMATCH"})
            return None
        notional = price * quantity
        if quantity < self.filters["min_qty"]:
            events.append({"side": side.value.upper(), "status": "BLOCKED_MIN_QTY"})
            return None
        if notional < self.filters["min_notional"]:
            events.append({"side": side.value.upper(), "status": "BLOCKED_MIN_NOTIONAL"})
            return None
        if notional > MAX_ORDER_NOTIONAL_USDT:
            events.append({"side": side.value.upper(), "status": "BLOCKED_MAX_NOTIONAL"})
            return None
        if side is Side.SELL and quantity > Decimal(self.account.position) * self.btc_per_sim_lot:
            events.append({"side": "SELL", "status": "BLOCKED_INSUFFICIENT_INVENTORY"})
            return None

        order = PaperOrder(
            order_id=self.next_order_id,
            side=side,
            price_ticks=price_ticks,
            size_lots=size_lots,
            quantity_btc=quantity,
        )
        self.next_order_id += 1
        events.append(
            {
                "order_id": order.order_id,
                "side": side.value.upper(),
                "price": str(price),
                "quantity_btc": str(quantity),
                "notional_usdt": str(notional),
                "status": order.status,
            }
        )
        return order

    @staticmethod
    def _decimal(value: Any, name: str) -> Decimal:
        try:
            number = Decimal(str(value))
        except Exception as exc:
            raise ValueError(f"Invalid {name}") from exc
        if not number.is_finite():
            raise ValueError(f"Invalid {name}")
        return number


def run_paper_loop(duration: float, interval: float) -> None:
    """Fetch only public Testnet endpoints and run the in-memory paper controller."""
    if duration <= 0 or interval <= 0:
        raise ValueError("Duration and interval must be positive")

    config = load_config()
    # This GET-only client exposes no account or order-submission methods.
    client = ReadOnlyTestnetMarketData()
    print("Connecting to Binance Spot Testnet public market data...")
    client.ping()
    filters = client.exchange_filters()
    controller = PaperController(config, filters)
    print("Mode: PAPER ONLY / READ ONLY")
    print("Strategy:", config.agent.type)
    print("BTC per simulation lot:", DEFAULT_BTC_PER_SIM_LOT, "(provisional paper scale)")
    print("Assumed fee rate:", DEFAULT_PAPER_FEE_RATE)
    print("Fill model: top-of-book touch-through proxy; no queue priority")
    print("Exchange order submission: DISABLED\n")

    deadline = time.monotonic() + duration
    while time.monotonic() < deadline and not controller.stopped_for_loss:
        market = client.market_ticker()
        row = controller.step(market)
        print(json.dumps(row, separators=(",", ":")))
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(interval, remaining))

    controller._cancel_resting()
    print("\nPaper session ended. No exchange orders were submitted.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, default=60.0, help="Run duration in seconds")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds")
    args = parser.parse_args()

    def stop_handler(_signum: int, _frame: Any) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGINT, stop_handler)
    try:
        run_paper_loop(args.duration, args.interval)
    except KeyboardInterrupt:
        print("\nStop requested. No exchange orders were submitted.")


if __name__ == "__main__":
    main()
