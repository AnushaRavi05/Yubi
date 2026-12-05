
import json
from datetime import datetime, UTC
from urllib.request import Request, urlopen


BINANCE_DEPTH_URL = (
    "https://data-api.binance.vision/api/v3/depth"
    "?symbol=BTCUSDT&limit=5"
)


def get_live_order_book():
    """
    Fetch the real BTCUSDT order book from Binance.
    This is public market data only.
    """

    request = Request(
        BINANCE_DEPTH_URL,
        headers={
            "User-Agent": "Yubi-Market-Making-Agent"
        },
    )

    with urlopen(request, timeout=5) as response:
        data = json.loads(
            response.read().decode("utf-8")
        )

    bids = [
        (float(price), float(quantity))
        for price, quantity in data["bids"]
    ]

    asks = [
        (float(price), float(quantity))
        for price, quantity in data["asks"]
    ]

    if not bids or not asks:
        raise RuntimeError("Empty Binance order book")

    best_bid, bid_quantity = bids[0]
    best_ask, ask_quantity = asks[0]

    if best_bid <= 0 or best_ask <= best_bid:
        raise RuntimeError("Invalid market prices")

    mid_price = (best_bid + best_ask) / 2

    spread = best_ask - best_bid

    total_quantity = bid_quantity + ask_quantity

    if total_quantity > 0:
        imbalance = (
            bid_quantity - ask_quantity
        ) / total_quantity

        microprice = (
            best_ask * bid_quantity
            + best_bid * ask_quantity
        ) / total_quantity
    else:
        imbalance = 0.0
        microprice = mid_price

    return {
        "symbol": "BTCUSDT",
        "timestamp": datetime.now(UTC).isoformat(),

        "best_bid": best_bid,
        "best_bid_quantity": bid_quantity,

        "best_ask": best_ask,
        "best_ask_quantity": ask_quantity,

        "mid_price": mid_price,
        "spread": spread,

        "imbalance": imbalance,
        "microprice": microprice,

        "source": "Binance",
        "mode": "READ_ONLY",
    }


if __name__ == "__main__":
    market = get_live_order_book()

    print("\n========== LIVE BTCUSDT ==========")

    for key, value in market.items():
        print(f"{key}: {value}")

    print("================================")
