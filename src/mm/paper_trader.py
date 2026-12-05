
import time
from datetime import datetime

from mm.live_quotes import calculate_live_quotes


# Paper-account configuration
INITIAL_USDT = 10_000.0
INITIAL_BTC = 0.0

ORDER_SIZE_BTC = 0.001
MAX_INVENTORY_BTC = 0.01

# Example fee assumption: 0.1% per fill
FEE_RATE = 0.001

REFRESH_SECONDS = 1


def run_paper_agent():
    cash = INITIAL_USDT
    inventory = INITIAL_BTC
    average_cost = 0.0
    realized_pnl = 0.0

    resting_bid = None
    resting_ask = None

    print("\n====================================")
    print(" YUBI AUTONOMOUS PAPER MARKET MAKER")
    print("====================================")
    print("Market: BTCUSDT")
    print("Mode: PAPER ONLY")
    print("Starting balance:", INITIAL_USDT, "USDT")
    print("Press Ctrl+C to stop\n")

    while True:
        try:
            market = calculate_live_quotes()

            best_bid = market["best_bid"]
            best_ask = market["best_ask"]
            mid = market["market_mid"]

            # Check whether previous resting orders
            # would have been crossed by the live market.
            if resting_bid is not None:
                buy_price = resting_bid

                if best_ask <= buy_price:
                    quantity = ORDER_SIZE_BTC
                    cost = quantity * buy_price
                    fee = cost * FEE_RATE
                    total_cost = cost + fee

                    if (
                        cash >= total_cost
                        and inventory + quantity
                        <= MAX_INVENTORY_BTC
                    ):
                        old_inventory = inventory

                        inventory += quantity
                        cash -= total_cost

                        if inventory > 0:
                            average_cost = (
                                old_inventory * average_cost
                                + total_cost
                            ) / inventory

                        print(
                            f"\nPAPER BUY: {quantity:.6f} BTC "
                            f"at {buy_price:.2f}"
                        )

                    resting_bid = None

            if resting_ask is not None:
                sell_price = resting_ask

                if best_bid >= sell_price:
                    quantity = min(
                        ORDER_SIZE_BTC,
                        inventory,
                    )

                    if quantity > 0:
                        proceeds = quantity * sell_price
                        fee = proceeds * FEE_RATE
                        net_proceeds = proceeds - fee

                        realized_pnl += (
                            net_proceeds
                            - quantity * average_cost
                        )

                        inventory -= quantity
                        cash += net_proceeds

                        print(
                            f"\nPAPER SELL: {quantity:.6f} BTC "
                            f"at {sell_price:.2f}"
                        )

                    resting_ask = None

            # Place new simulated resting quotes.
            if resting_bid is None:
                if inventory < MAX_INVENTORY_BTC:
                    resting_bid = market["recommended_bid"]

            if resting_ask is None:
                if inventory > 0:
                    resting_ask = market["recommended_ask"]

            # Mark account to current market mid-price.
            equity = cash + inventory * mid
            total_pnl = equity - INITIAL_USDT

            timestamp = datetime.now().strftime(
                "%H:%M:%S"
            )

            print("\n------------------------------------")
            print(f"Time: {timestamp}")
            print(f"BTCUSDT mid: {mid:.2f}")
            print(f"Agent bid: {market['recommended_bid']:.2f}")
            print(f"Agent ask: {market['recommended_ask']:.2f}")

            print(f"Cash: {cash:.2f} USDT")
            print(f"Inventory: {inventory:.6f} BTC")
            print(f"Equity: {equity:.2f} USDT")

            print(f"Realized PnL: {realized_pnl:.4f} USDT")
            print(f"Total PnL: {total_pnl:.4f} USDT")

            print("Execution: PAPER ONLY")

        except Exception as error:
            print("\nMarket-data or simulation error:")
            print(error)
            print("No new order created this cycle.")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    try:
        run_paper_agent()
    except KeyboardInterrupt:
        print("\nPaper agent stopped safely.")
