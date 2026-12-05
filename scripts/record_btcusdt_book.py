
"""Record public BTCUSDT order-book snapshots for V5 calibration."""

import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

URL = "https://data-api.binance.vision/api/v3/depth"
SYMBOL = "BTCUSDT"
DURATION_SECONDS = 30 * 60
INTERVAL_SECONDS = 2

OUTPUT = Path("data/calibration/BTCUSDT_book.csv")


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": "Yubi-V5-Calibration/1.0"})

    started = time.monotonic()
    next_capture = started
    count = 0

    columns = [
        "timestamp",
        "best_bid",
        "best_bid_qty",
        "best_ask",
        "best_ask_qty",
        "mid_price",
        "spread",
        "spread_bps",
        "bid_depth_5",
        "ask_depth_5",
        "imbalance_5",
    ]

    print("Recording BTCUSDT order book...")
    print("Duration: 30 minutes")
    print("Interval: 2 seconds")
    print("This is public market data only. No orders will be placed.")

    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        while time.monotonic() - started < DURATION_SECONDS:
            try:
                response = session.get(
                    URL,
                    params={"symbol": SYMBOL, "limit": 20},
                    timeout=10,
                )
                response.raise_for_status()
                book = response.json()

                bids = book["bids"]
                asks = book["asks"]

                if not bids or not asks:
                    raise RuntimeError("Order book is empty")

                best_bid = float(bids[0][0])
                best_bid_qty = float(bids[0][1])
                best_ask = float(asks[0][0])
                best_ask_qty = float(asks[0][1])

                mid = (best_bid + best_ask) / 2
                spread = best_ask - best_bid

                bid_depth = sum(float(level[1]) for level in bids[:5])
                ask_depth = sum(float(level[1]) for level in asks[:5])

                total_depth = bid_depth + ask_depth
                imbalance = (
                    (bid_depth - ask_depth) / total_depth
                    if total_depth > 0 else 0
                )

                writer.writerow({
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "best_bid": best_bid,
                    "best_bid_qty": best_bid_qty,
                    "best_ask": best_ask,
                    "best_ask_qty": best_ask_qty,
                    "mid_price": mid,
                    "spread": spread,
                    "spread_bps": spread / mid * 10000,
                    "bid_depth_5": bid_depth,
                    "ask_depth_5": ask_depth,
                    "imbalance_5": imbalance,
                })

                file.flush()
                count += 1

                if count % 30 == 0:
                    print(f"Captured {count} snapshots")

            except (requests.RequestException, ValueError, KeyError) as exc:
                print("Snapshot error:", exc)

            next_capture += INTERVAL_SECONDS
            delay = next_capture - time.monotonic()

            if delay > 0:
                time.sleep(delay)

    print("\nRecording complete.")
    print("Snapshots:", count)
    print("Saved to:", OUTPUT.resolve())


if __name__ == "__main__":
    main()
