
"""Record synchronized BTCUSDT order-book snapshots and aggregate trades.

Public Binance market-data endpoints only.
No API keys and no order placement.
"""

import csv
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "calibration"

BOOK_FILE = DATA_DIR / "BTCUSDT_sync_book.csv"
TRADES_FILE = DATA_DIR / "BTCUSDT_sync_trades.csv"

BASE_URL = "https://data-api.binance.vision"
SYMBOL = "BTCUSDT"

DURATION_SECONDS = 30 * 60
BOOK_INTERVAL_SECONDS = 2
BOOK_DEPTH_LIMIT = 20

session = requests.Session()
session.headers.update({
    "User-Agent": "BTCUSDT-Public-Paper-Calibration/1.0"
})


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def get_json(path, params=None):
    url = BASE_URL + path

    response = session.get(
        url,
        params=params,
        timeout=15,
    )

    response.raise_for_status()
    return response.json()


def record_book(writer):
    data = get_json(
        "/api/v3/depth",
        {
            "symbol": SYMBOL,
            "limit": BOOK_DEPTH_LIMIT,
        },
    )

    bids = data["bids"]
    asks = data["asks"]

    best_bid = float(bids[0][0])
    best_bid_qty = float(bids[0][1])

    best_ask = float(asks[0][0])
    best_ask_qty = float(asks[0][1])

    mid_price = (best_bid + best_ask) / 2
    spread = best_ask - best_bid

    bid_depth_5 = sum(
        float(level[1]) for level in bids[:5]
    )

    ask_depth_5 = sum(
        float(level[1]) for level in asks[:5]
    )

    total_depth = bid_depth_5 + ask_depth_5

    imbalance_5 = (
        (bid_depth_5 - ask_depth_5) / total_depth
        if total_depth > 0
        else 0.0
    )

    writer.writerow({
        "timestamp": utc_now(),
        "best_bid": best_bid,
        "best_bid_qty": best_bid_qty,
        "best_ask": best_ask,
        "best_ask_qty": best_ask_qty,
        "mid_price": mid_price,
        "spread": spread,
        "spread_bps": spread / mid_price * 10_000,
        "bid_depth_5": bid_depth_5,
        "ask_depth_5": ask_depth_5,
        "imbalance_5": imbalance_5,
    })


def record_trades(writer, start_time_ms, last_trade_id):
    params = {
        "symbol": SYMBOL,
        "startTime": start_time_ms,
        "limit": 1000,
    }

    if last_trade_id is not None:
        params.pop("startTime", None)
        params["fromId"] = last_trade_id + 1

    trades = get_json(
        "/api/v3/aggTrades",
        params,
    )

    newest_id = last_trade_id

    for trade in trades:
        trade_id = int(trade["a"])

        if last_trade_id is not None and trade_id <= last_trade_id:
            continue

        price = float(trade["p"])
        quantity = float(trade["q"])
        buyer_is_maker = bool(trade["m"])

        # If buyer is maker, the aggressive side is SELL.
        aggressor_side = (
            "SELL" if buyer_is_maker else "BUY"
        )

        writer.writerow({
            "trade_id": trade_id,
            "timestamp": datetime.fromtimestamp(
                int(trade["T"]) / 1000,
                timezone.utc,
            ).isoformat(),
            "price": price,
            "quantity": quantity,
            "quote_quantity": price * quantity,
            "buyer_is_maker": buyer_is_maker,
            "aggressor_side": aggressor_side,
        })

        if newest_id is None or trade_id > newest_id:
            newest_id = trade_id

    return newest_id, len(trades)


def main():
    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    start_time_ms = int(time.time() * 1000)
    end_time = time.monotonic() + DURATION_SECONDS

    book_fields = [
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

    trade_fields = [
        "trade_id",
        "timestamp",
        "price",
        "quantity",
        "quote_quantity",
        "buyer_is_maker",
        "aggressor_side",
    ]

    last_trade_id = None
    book_count = 0
    trade_count = 0
    errors = 0

    print("Starting synchronized BTCUSDT recording")
    print(f"Duration: {DURATION_SECONDS // 60} minutes")
    print(f"Book interval: {BOOK_INTERVAL_SECONDS} seconds")
    print("Read-only public market data")
    print("Press Ctrl+C to stop early")
    print()

    with (
        BOOK_FILE.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as book_file,
        TRADES_FILE.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as trade_file,
    ):

        book_writer = csv.DictWriter(
            book_file,
            fieldnames=book_fields,
        )

        trade_writer = csv.DictWriter(
            trade_file,
            fieldnames=trade_fields,
        )

        book_writer.writeheader()
        trade_writer.writeheader()

        next_book_time = time.monotonic()

        try:
            while time.monotonic() < end_time:

                now = time.monotonic()

                if now >= next_book_time:
                    try:
                        record_book(book_writer)
                        book_file.flush()
                        book_count += 1

                    except requests.RequestException as exc:
                        errors += 1
                        print(f"Book request error: {exc}")

                    next_book_time = (
                        now + BOOK_INTERVAL_SECONDS
                    )

                try:
                    last_trade_id, received = record_trades(
                        trade_writer,
                        start_time_ms,
                        last_trade_id,
                    )

                    trade_file.flush()
                    trade_count += received

                except requests.RequestException as exc:
                    errors += 1
                    print(f"Trade request error: {exc}")

                print(
                    f"\rBook snapshots: {book_count} | "
                    f"Trade records: {trade_count} | "
                    f"Request errors: {errors}",
                    end="",
                    flush=True,
                )

                time.sleep(1)

        except KeyboardInterrupt:
            print("\nRecording stopped by user.")

    print()
    print()
    print("Recording complete.")
    print(f"Book snapshots: {book_count}")
    print(f"Trade records: {trade_count}")
    print(f"Request errors: {errors}")
    print(f"Book file: {BOOK_FILE}")
    print(f"Trade file: {TRADES_FILE}")


if __name__ == "__main__":
    main()
