
"""Independent fail-closed risk checks for Binance Spot Testnet."""

from decimal import Decimal
from typing import Any

from mm.testnet_config import TestnetSettings


class TestnetRiskError(RuntimeError):
    pass


class TestnetRiskManager:
    def __init__(self, settings: TestnetSettings) -> None:
        self.settings = settings

    @staticmethod
    def _decimal(value: Any, name: str) -> Decimal:
        try:
            result = Decimal(str(value))
        except Exception as exc:
            raise TestnetRiskError(f"Invalid {name}") from exc

        if not result.is_finite():
            raise TestnetRiskError(f"Invalid {name}")

        return result

    def validate_order(
        self,
        side: str,
        price: Decimal,
        quantity: Decimal,
        current_position_btc: Decimal,
        open_orders: list[dict],
        daily_pnl_usdt: Decimal,
        filters: dict[str, Decimal],
    ) -> None:
        """Raise TestnetRiskError unless the proposed order passes every check."""

        if not self.settings.can_submit_orders:
            raise TestnetRiskError(
                "Order blocked: trading disabled, emergency stop engaged, "
                "or API credentials missing"
            )

        if side not in {"BUY", "SELL"}:
            raise TestnetRiskError("Side must be BUY or SELL")

        price = self._decimal(price, "price")
        quantity = self._decimal(quantity, "quantity")
        position = self._decimal(current_position_btc, "position")
        daily_pnl = self._decimal(daily_pnl_usdt, "daily PnL")

        if price <= 0 or quantity <= 0:
            raise TestnetRiskError("Price and quantity must be positive")

        if len(open_orders) >= self.settings.max_open_orders:
            raise TestnetRiskError("Maximum open-order count reached")

        if daily_pnl <= -Decimal(str(self.settings.max_daily_loss_usdt)):
            raise TestnetRiskError("Daily loss limit reached")

        tick_size = filters["tick_size"]
        step_size = filters["step_size"]
        min_qty = filters["min_qty"]
        min_notional = filters["min_notional"]

        if tick_size <= 0 or step_size <= 0:
            raise TestnetRiskError("Invalid exchange tick or step size")

        if price % tick_size != 0:
            raise TestnetRiskError("Price does not match exchange tick size")

        if quantity % step_size != 0:
            raise TestnetRiskError("Quantity does not match exchange step size")

        if quantity < min_qty:
            raise TestnetRiskError("Quantity is below exchange minimum")

        notional = price * quantity

        if notional < min_notional:
            raise TestnetRiskError("Order is below exchange minimum notional")

        if notional > Decimal(
            str(self.settings.max_order_notional_usdt)
        ):
            raise TestnetRiskError("Maximum order notional exceeded")

        # Include remaining quantities of existing open orders.
        pending_buys = Decimal("0")
        pending_sells = Decimal("0")

        for order in open_orders:
            order_side = order.get("side")
            remaining = (
                self._decimal(order.get("origQty", "0"), "open order quantity")
                - self._decimal(
                    order.get("executedQty", "0"),
                    "executed quantity",
                )
            )

            if remaining < 0:
                raise TestnetRiskError("Invalid remaining open-order quantity")

            if order_side == "BUY":
                pending_buys += remaining
            elif order_side == "SELL":
                pending_sells += remaining
            else:
                raise TestnetRiskError("Unknown side in existing open order")

        proposed_buys = pending_buys
        proposed_sells = pending_sells

        if side == "BUY":
            proposed_buys += quantity
        else:
            proposed_sells += quantity

        max_position = Decimal(
            str(self.settings.max_position_btc)
        )

        # Worst-case exposure if every outstanding order fills.
        maximum_long = position + proposed_buys
        maximum_short = position - proposed_sells

        if maximum_long > max_position:
            raise TestnetRiskError("Maximum long BTC position exceeded")

        if maximum_short < -max_position:
            raise TestnetRiskError("Maximum short BTC position exceeded")

        # Binance Spot does not support opening a short position
        # without borrowing. Do not permit an order to sell more BTC
        # than the available position.
        if side == "SELL" and quantity > position - pending_sells:
            raise TestnetRiskError(
                "Sell quantity exceeds available BTC after pending sells"
            )

    def cancel_all_if_stopped(self, client) -> list[dict]:
        """Cancel outstanding BTCUSDT orders when emergency stop is engaged."""

        if not self.settings.emergency_stop:
            return []

        open_orders = client.open_orders()
        results = []

        for order in open_orders:
            order_id = order.get("orderId")

            if order_id is None:
                raise TestnetRiskError(
                    "Cannot safely identify an open order for cancellation"
                )

            results.append(client.cancel_order(int(order_id)))

        return results
