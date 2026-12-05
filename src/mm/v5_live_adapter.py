from decimal import Decimal, ROUND_HALF_UP, ROUND_FLOOR

from mm.config import load_config
from mm.agent.registry import make_agent
from mm.agent.interface import Observation
from mm.testnet_config import TestnetSettings
from mm.binance_testnet import BinanceTestnetClient

# Explicit adapter scale. This is NOT a native V5 lot definition.
BTC_PER_SIM_LOT = Decimal("0.00002")


def main():
    config = load_config()
    settings = TestnetSettings.from_environment()
    client = BinanceTestnetClient(settings)

    print("Fetching Binance Spot Testnet market data...")
    book = client.market_ticker()
    filters = client.exchange_filters()

    tick_size = filters["tick_size"]
    config_tick = Decimal(str(config.instrument.tick_size))

    if tick_size != config_tick:
        raise RuntimeError(
            f"Tick-size mismatch: V5={config_tick}, exchange={tick_size}"
        )

    bid = Decimal(book["bidPrice"])
    ask = Decimal(book["askPrice"])

    if bid <= 0 or ask <= bid:
        raise RuntimeError("Invalid Testnet bid/ask")

    # Use midpoint as the initial V5 reference price.
    mid = (bid + ask) / Decimal("2")
    price_ticks = int(
        (mid / tick_size).to_integral_value(rounding=ROUND_HALF_UP)
    )

    agent = make_agent(config)

    observation = Observation(
        step=0,
        position=0,
        cash=0,
        own_fills=(),
        last_step_trades=(),
        last_trade_price=price_ticks,
        posted_bid=None,
        posted_ask=None,
    )

    quote = agent.quote(observation)

    def convert_price(ticks):
        if ticks is None:
            return None
        return Decimal(ticks) * tick_size

    def convert_quantity(lots):
        raw = Decimal(lots) * BTC_PER_SIM_LOT
        step = filters["step_size"]
        return (
            (raw / step).to_integral_value(rounding=ROUND_FLOOR)
            * step
        )

    buy_price = convert_price(quote.bid_price)
    sell_price = convert_price(quote.ask_price)
    buy_qty = convert_quantity(quote.bid_size)
    sell_qty = convert_quantity(quote.ask_size)

    print("\n========== V5 TESTNET QUOTES ==========")
    print("Strategy:", config.agent.type)
    print("Symbol: BTCUSDT")
    print("Mode: READ ONLY")
    print("Best bid:", bid)
    print("Best ask:", ask)
    print("Midpoint reference:", mid)
    print("Exchange tick size:", tick_size)
    print("Simulation lot conversion:", BTC_PER_SIM_LOT, "BTC")

    print("\nV5 strategy output:")
    print("Fair value (ticks):", quote.fair_value)
    print("Half spread (ticks):", agent.half_spread)
    print("Toxicity-aware quote generation: enabled")

    print("\nConverted quote candidates:")
    print("BUY price:", buy_price)
    print("BUY quantity:", buy_qty, "BTC")
    print("BUY notional:", buy_price * buy_qty)

    print("SELL price:", sell_price)
    print("SELL quantity:", sell_qty, "BTC")
    print("SELL notional:", sell_price * sell_qty)

    print("\nPassive quote checks:")
    print("BUY below best ask:", buy_price < ask)
    print("SELL above best bid:", sell_price > bid)

    for side, price, quantity in (
        ("BUY", buy_price, buy_qty),
        ("SELL", sell_price, sell_qty),
    ):
        if price is None or quantity <= 0:
            raise RuntimeError(f"Invalid {side} quote")
        if quantity < filters["min_qty"]:
            raise RuntimeError(f"{side} quantity below exchange minimum")
        if price * quantity < filters["min_notional"]:
            raise RuntimeError(f"{side} notional below exchange minimum")

    print("\nExchange quantity and notional checks: PASSED")
    print("Order submission: DISABLED")
    print("No orders were placed.")
    print("=======================================")


if __name__ == "__main__":
    main()
