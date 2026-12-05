
import threading
import time
from datetime import datetime

from mm.live_quotes import calculate_live_quotes


INITIAL_USDT = 10_000.0
ORDER_SIZE_BTC = 0.001
MAX_INVENTORY_BTC = 0.01
FEE_RATE = 0.001
REFRESH_SECONDS = 1


class PaperTradingEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None

        self.cash = INITIAL_USDT
        self.inventory = 0.0
        self.average_cost = 0.0
        self.realized_pnl = 0.0

        self.resting_bid = None
        self.resting_ask = None

        self.latest = {
            "running": False,
            "mode": "PAPER_ONLY",
            "cash": self.cash,
            "inventory": self.inventory,
            "equity": self.cash,
            "realized_pnl": 0.0,
            "total_pnl": 0.0,
            "message": "Paper trader stopped",
        }

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return {
                    "running": True,
                    "message": "Paper trader is already running",
                }

            self.stop_event.clear()

            self.thread = threading.Thread(
                target=self._run,
                daemon=True,
            )
            self.thread.start()

        return {
            "running": True,
            "message": "Paper trader started",
        }

    def stop(self):
        self.stop_event.set()

        return {
            "running": False,
            "message": "Stop requested",
        }

    def status(self):
        with self.lock:
            result = dict(self.latest)

        result["running"] = bool(
            self.thread and self.thread.is_alive()
        )

        return result

    def _run(self):
        while not self.stop_event.is_set():
            try:
                market = calculate_live_quotes()

                best_bid = market["best_bid"]
                best_ask = market["best_ask"]
                mid = market["market_mid"]

                # Simulate a buy when the market crosses
                # the resting paper bid.
                if self.resting_bid is not None:
                    if best_ask <= self.resting_bid:
                        price = self.resting_bid
                        quantity = ORDER_SIZE_BTC

                        cost = price * quantity
                        fee = cost * FEE_RATE

                        if (
                            self.cash >= cost + fee
                            and self.inventory + quantity
                            <= MAX_INVENTORY_BTC
                        ):
                            old_inventory = self.inventory

                            self.inventory += quantity
                            self.cash -= cost + fee

                            self.average_cost = (
                                old_inventory * self.average_cost
                                + cost + fee
                            ) / self.inventory

                        self.resting_bid = None

                # Simulate a sell when the market crosses
                # the resting paper ask.
                if self.resting_ask is not None:
                    if best_bid >= self.resting_ask:
                        quantity = min(
                            ORDER_SIZE_BTC,
                            self.inventory,
                        )

                        if quantity > 0:
                            price = self.resting_ask
                            proceeds = price * quantity
                            fee = proceeds * FEE_RATE

                            self.realized_pnl += (
                                proceeds - fee
                                - quantity * self.average_cost
                            )

                            self.cash += proceeds - fee
                            self.inventory -= quantity

                        self.resting_ask = None

                # Maintain simulated resting quotes.
                if self.resting_bid is None:
                    if self.inventory < MAX_INVENTORY_BTC:
                        self.resting_bid = (
                            market["recommended_bid"]
                        )

                if self.resting_ask is None:
                    if self.inventory > 0:
                        self.resting_ask = (
                            market["recommended_ask"]
                        )

                equity = self.cash + self.inventory * mid
                total_pnl = equity - INITIAL_USDT

                with self.lock:
                    self.latest = {
                        "running": True,
                        "mode": "PAPER_ONLY",
                        "symbol": market["symbol"],
                        "timestamp": datetime.now().isoformat(),

                        "market_mid": mid,
                        "recommended_bid": market[
                            "recommended_bid"
                        ],
                        "recommended_ask": market[
                            "recommended_ask"
                        ],

                        "cash": self.cash,
                        "inventory": self.inventory,
                        "equity": equity,
                        "realized_pnl": self.realized_pnl,
                        "total_pnl": total_pnl,

                        "resting_bid": self.resting_bid,
                        "resting_ask": self.resting_ask,
                        "message": "Paper trading active",
                    }

            except Exception as error:
                with self.lock:
                    self.latest["message"] = str(error)

            self.stop_event.wait(REFRESH_SECONDS)

        with self.lock:
            self.latest["running"] = False
            self.latest["message"] = "Paper trader stopped"


paper_engine = PaperTradingEngine()
