
"""Validate order-book sample consistency."""

import csv
import statistics
from pathlib import Path

FILE = Path("data/calibration/BTCUSDT_book.csv")


def main():
    with FILE.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    spreads = [float(r["spread"]) for r in rows]
    timestamps = [r["timestamp"] for r in rows]

    intervals = []

    from datetime import datetime

    parsed = [
        datetime.fromisoformat(t)
        for t in timestamps
    ]

    for previous, current in zip(parsed, parsed[1:]):
        intervals.append((current - previous).total_seconds())

    print("\n========== DATA QUALITY REPORT ==========")
    print("Total snapshots:", len(rows))
    print("Positive spread:", sum(s > 0 for s in spreads))
    print("Zero spread:", sum(s == 0 for s in spreads))
    print("Negative spread:", sum(s < 0 for s in spreads))

    print("Median sampling interval:",
          round(statistics.median(intervals), 3), "seconds")
    print("Maximum sampling interval:",
          round(max(intervals), 3), "seconds")

    print("Missing timestamps:", sum(not t for t in timestamps))
    print("Unique timestamps:", len(set(timestamps)))

    print("=========================================")


if __name__ == "__main__":
    main()
