
"""Download 30 days of BTCUSDT 1-minute candles for offline calibration."""

import csv
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

BASE_URL = "https://data-api.binance.vision"
SYMBOL = "BTCUSDT"
INTERVAL = "1m"
DAYS = 30
LIMIT = 1000

OUTPUT = Path("data/calibration/BTCUSDT_1m.csv")

COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "trade_count",
    "taker_buy_base_volume",
    "taker_buy_quote_volume",
]


def main():
    session = requests.Session()
    session.headers.update({"User-Agent": "Yubi-V5-Calibration/1.0"})

    end_time = int(time.time() * 1000)
    start_time = int(
        (datetime.now(timezone.utc) - timedelta(days=DAYS)).timestamp()
        * 1000
    )

    current = start_time
    candles = []

    print(f"Downloading {DAYS} days of {SYMBOL} {INTERVAL} candles...")

    while current < end_time:
        response = session.get(
            f"{BASE_URL}/api/v3/klines",
            params={
                "symbol": SYMBOL,
                "interval": INTERVAL,
                "startTime": current,
                "endTime": end_time,
                "limit": LIMIT,
            },
            timeout=20,
        )
        response.raise_for_status()

        batch = response.json()

        if not batch:
            break

        candles.extend(batch)

        last_open_time = int(batch[-1][0])
        next_time = last_open_time + 60_000

        if next_time <= current:
            raise RuntimeError("Historical data pagination did not advance")

        current = next_time

        print(f"Downloaded candles: {len(candles)}")

        time.sleep(0.15)

    # Exclude an unfinished candle.
    now_ms = int(time.time() * 1000)
    candles = [
        candle for candle in candles
        if int(candle[6]) < now_ms
    ]

    if not candles:
        raise RuntimeError("No completed historical candles were downloaded")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)

        for candle in candles:
            writer.writerow(candle[:11])

    first_time = datetime.fromtimestamp(
        int(candles[0][0]) / 1000, timezone.utc
    )
    last_time = datetime.fromtimestamp(
        int(candles[-1][0]) / 1000, timezone.utc
    )

    print("\nDownload complete.")
    print("Symbol:", SYMBOL)
    print("Interval:", INTERVAL)
    print("Candles:", len(candles))
    print("First candle:", first_time)
    print("Last candle:", last_time)
    print("Saved to:", OUTPUT.resolve())


if __name__ == "__main__":
    main()
