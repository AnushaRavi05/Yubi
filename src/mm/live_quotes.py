
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING

from mm.live_market import get_live_order_book


TICK_SIZE = Decimal("0.01")


def round_down_to_tick(price):
    price = Decimal(str(price))

    return (
        (price / TICK_SIZE).to_integral_value(
            rounding=ROUND_FLOOR
        )
        * TICK_SIZE
    )


def round_up_to_tick(price):
    price = Decimal(str(price))

    return (
        (price / TICK_SIZE).to_integral_value(
            rounding=ROUND_CEILING
        )
        * TICK_SIZE
    )


def calculate_live_quotes():
    market = get_live_order_book()

    mid = Decimal(str(market["mid_price"]))
    microprice = Decimal(str(market["microprice"]))
    spread = Decimal(str(market["spread"]))

    # Keep at least one tick between the quote center
    # and each side of our paper quote.
    half_spread = max(
        spread / Decimal("2"),
        TICK_SIZE,
    )

    raw_bid = microprice - half_spread
    raw_ask = microprice + half_spread

    recommended_bid = round_down_to_tick(raw_bid)
    recommended_ask = round_up_to_tick(raw_ask)

    imbalance = market["imbalance"]

    if imbalance > 0.25:
        market_bias = "BUY-SIDE PRESSURE"
    elif imbalance < -0.25:
        market_bias = "SELL-SIDE PRESSURE"
    else:
        market_bias = "BALANCED"
    return {
        "symbol": market["symbol"],
        "market_mid": float(mid),
        "fair_value_estimate": float(microprice),
        "market_spread": float(spread),

        "best_bid": market["best_bid"],
        "best_ask": market["best_ask"],

        "order_book_imbalance": imbalance,
        "market_bias": market_bias,

        "recommended_bid": float(recommended_bid),
        "recommended_ask": float(recommended_ask),

        "execution": "PAPER_ONLY",
    }



if __name__ == "__main__":
    result = calculate_live_quotes()

    print("\n====== LIVE PAPER QUOTES ======")

    for key, value in result.items():
        print(f"{key}: {value}")

    print("==============================")
