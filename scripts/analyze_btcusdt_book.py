
"""Analyze BTCUSDT order-book snapshots for V5 calibration."""

import csv
import math
import statistics
from pathlib import Path

FILE = Path("data/calibration/BTCUSDT_book.csv")


def percentile(values, p):
    values = sorted(values)
    if not values:
        return 0.0

    index = (len(values) - 1) * p / 100
    lo = math.floor(index)
    hi = math.ceil(index)

    if lo == hi:
        return values[lo]

    return values[lo] * (hi - index) + values[hi] * (index - lo)


def report(name, values, unit=""):
    print(f"{name}:")
    print(f"  Median: {statistics.median(values):.6f} {unit}")
    print(f"  P90:    {percentile(values, 90):.6f} {unit}")
    print(f"  P95:    {percentile(values, 95):.6f} {unit}")
    print(f"  Min:    {min(values):.6f} {unit}")
    print(f"  Max:    {max(values):.6f} {unit}")


def main():
    if not FILE.exists():
        raise FileNotFoundError(FILE)

    with FILE.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError("No order-book snapshots found")

    spreads = []
    spread_bps = []
    bid_depth = []
    ask_depth = []
    imbalances = []
    crossed = 0
    locked = 0

    for row in rows:
        bid = float(row["best_bid"])
        ask = float(row["best_ask"])
        mid = float(row["mid_price"])

        if bid > ask:
            crossed += 1
            continue

        if bid == ask:
            locked += 1

        spreads.append(ask - bid)
        spread_bps.append(float(row["spread_bps"]))
        bid_depth.append(float(row["bid_depth_5"]))
        ask_depth.append(float(row["ask_depth_5"]))
        imbalances.append(float(row["imbalance_5"]))

    if not spreads:
        raise ValueError("No valid uncrossed snapshots")

    print("\n========== BTCUSDT ORDER-BOOK REPORT ==========")
    print("Total snapshots:", len(rows))
    print("Valid snapshots:", len(spreads))
    print("Crossed snapshots:", crossed)
    print("Locked snapshots:", locked)

    print("\n--- Quoted Spread ---")
    report("Spread (USDT)", spreads, "USDT")
    report("Spread (bps)", spread_bps, "bps")

    print("\n--- Top Five Levels ---")
    report("Bid depth", bid_depth, "BTC")
    report("Ask depth", ask_depth, "BTC")

    total_depth = [
        b + a for b, a in zip(bid_depth, ask_depth)
    ]
    report("Combined depth", total_depth, "BTC")

    print("\n--- Order-book Imbalance ---")
    report("Imbalance", imbalances)

    print("\n--- Summary ---")
    print("Average spread (USDT):", round(statistics.mean(spreads), 6))
    print("Average spread (bps):", round(statistics.mean(spread_bps), 6))
    print("Average combined top-5 depth (BTC):",
          round(statistics.mean(total_depth), 6))
    print("Average imbalance:", round(statistics.mean(imbalances), 6))

    print("\n================================================")
    print("Note: Snapshot depth is displayed liquidity,")
    print("not guaranteed executable liquidity or queue priority.")


if __name__ == "__main__":
    main()
