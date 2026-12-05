
import csv
import statistics
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "calibration"


def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def parse_time(value):
    value = value.strip()

    # Exchange timestamps may be Unix seconds or milliseconds.
    if value.replace(".", "", 1).isdigit():
        number = float(value)
        if number > 10_000_000_000:
            number /= 1000
        return datetime.fromtimestamp(number, timezone.utc)

    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def percentile(values, pct):
    values = sorted(values)
    index = int((len(values) - 1) * pct)
    return values[index]


books = read_csv("BTCUSDT_sync_book.csv")
trades = read_csv("BTCUSDT_sync_trades.csv")

if not books or not trades:
    raise SystemExit("ERROR: One or both CSV files are empty.")

book_times = [parse_time(row["timestamp"]) for row in books]
trade_times = [parse_time(row["timestamp"]) for row in trades]

spreads = [float(row["spread_bps"]) for row in books]
imbalances = [float(row["imbalance_5"]) for row in books]

buy_volume = sum(
    float(row["quantity"])
    for row in trades
    if row["aggressor_side"].upper() == "BUY"
)
sell_volume = sum(
    float(row["quantity"])
    for row in trades
    if row["aggressor_side"].upper() == "SELL"
)

total_volume = buy_volume + sell_volume
trade_imbalance = (
    (buy_volume - sell_volume) / total_volume
    if total_volume else 0
)

overlap_start = max(min(book_times), min(trade_times))
overlap_end = min(max(book_times), max(trade_times))

print("\n=== SYNCHRONIZED BTCUSDT DATA REPORT ===")
print(f"Book snapshots: {len(books)}")
print(f"Trade records:  {len(trades)}")
print(f"Book time span:   {min(book_times)} to {max(book_times)}")
print(f"Trade time span:  {min(trade_times)} to {max(trade_times)}")
print(f"Overlap:          {overlap_start} to {overlap_end}")

print("\n=== ORDER BOOK ===")
print(f"Median spread: {statistics.median(spreads):.6f} bps")
print(f"P95 spread:    {percentile(spreads, 0.95):.6f} bps")
print(f"Median imbalance: {statistics.median(imbalances):.6f}")

print("\n=== AGGRESSIVE TRADE FLOW ===")
print(f"Aggressive BUY volume:  {buy_volume:.6f} BTC")
print(f"Aggressive SELL volume: {sell_volume:.6f} BTC")
print(f"Total volume:           {total_volume:.6f} BTC")
print(f"Trade-flow imbalance:   {trade_imbalance:.6f}")

print("\nRead-only analysis. No orders were placed.")
