
from decimal import Decimal, ROUND_DOWN

from mm.testnet_config import TestnetSettings
from mm.binance_testnet import BinanceTestnetClient


def floor_to_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(
        rounding=ROUND_DOWN
    ) * step


def main():
    settings = TestnetSettings.from_environment()
    client = BinanceTestnetClient(settings)

    print("=== TESTNET READ-ONLY PREFLIGHT ===")

    # Public endpoints only; no order submission.
    client.ping()
    print("Testnet ping: OK")

    ticker = client.market_ticker()
    bid = Decimal(ticker["bidPrice"])
    ask = Decimal(ticker["askPrice"])

    print(f"Best bid: {bid}")
    print(f"Best ask: {ask}")

    if bid <= 0 or ask <= bid:
        raise RuntimeError("Invalid market prices")

    filters = client.exchange_filters()
    print("\nExchange filters:")
    for name, value in filters.items():
        print(f"  {name}: {value}")

    # Prepare a small candidate quote at the current best bid.
    # This is only a calculation, not an order.
    price = floor_to_step(bid, filters["tick_size"])
    quantity = floor_to_step(
        Decimal("0.0005"),
        filters["step_size"],
    )
    notional = price * quantity

    print("\nCandidate BUY quote (not submitted):")
    print(f"  Price: {price}")
    print(f"  Quantity: {quantity} BTC")
    print(f"  Notional: {notional} USDT")

    print("\nTrading enabled:", settings.trading_enabled)
    print("Emergency stop:", settings.emergency_stop)
    print("Can submit orders:", settings.can_submit_orders)

    print("\nPreflight complete. No orders were placed.")


if __name__ == "__main__":
    main()
