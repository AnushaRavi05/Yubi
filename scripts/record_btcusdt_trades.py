
"""Record public BTCUSDT aggregate trades for offline calibration."""

import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://data-api.binance.vision"
OUTPUT = Path("data/calibration/BTCUSDT_trades.csv")
DURATION_SECONDS = 30 * 60
POLL_SECONDS = 2
LIMIT = 1000


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": "Yubi-V5-Calibration/1.0"})

    last_id = None
    seen_ids = set()
    count = 0
    started = time.monotonic()
    next_poll = started

    columns = [
        "trade_id",
        "timestamp",
        "price",
        "quantity",
        "quote_quantity",
        "buyer_is_maker",
        "aggressor_side",
    ]

    print("Recording BTCUSDT aggregate trades...")
    print("Duration: 30 minutes")
    print("Polling interval: 2 seconds")
    print("Read-only: no orders will be placed.")

    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        while time.monotonic() - started < DURATION_SECONDS:
            try:
                params = {"symbol": "BTCUSDT", "limit": LIMIT}

                if last_id is not None:
                    params["fromId"] = last_id + 1

                response = session.get(
                    f"{BASE_URL}/api/v3/aggTrades",
                    params=params,
                    timeout=15,
                )
                response.raise_for_status()

                trades = response.json()

                for trade in trades:
                    trade_id = int(trade["a"])

                    if trade_id in seen_ids:
                        continue

                    seen_ids.add(trade_id)
                    last_id = max(last_id or trade_id, trade_id)

                    buyer_is_maker = bool(trade["m"])

                    writer.writerow({
                        "trade_id": trade_id,
                        "timestamp": datetime.fromtimestamp(
                            int(trade["T"]) / 1000,
                            timezone.utc,
                        ).isoformat(),
                        "price": trade["p"],
                        "quantity": trade["q"],
                        "quote_quantity": float(trade["p"]) * float(trade["q"]),
                        "buyer_is_maker": buyer_is_maker,
                        "aggressor_side": (
                            "SELL" if buyer_is_maker else "BUY"
                        ),
                    })

                    count += 1

                file.flush()

                if count and count % 1000 < len(trades):
                    print("Trades recorded:", count)

            except (requests.RequestException, ValueError, KeyError) as exc:
                print("Trade collection error:", exc)

            next_poll += POLL_SECONDS
            delay = next_poll - time.monotonic()

            if delay > 0:
                time.sleep(delay)
            else:
                next_poll = time.monotonic()

    print("\nRecording complete.")
    print("Unique aggregate trades:", count)
    print("Saved to:", OUTPUT.resolve())


if __name__ == "__main__":
    main()
