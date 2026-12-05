
import csv
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

DATA_FILE = Path("data/calibration/BTCUSDT_trades.csv")


def percentile(values, percent):
    if not values:
        return 0.0

    values = sorted(values)
    index = (len(values) - 1) * percent / 100
    lower = int(index)
    upper = min(lower + 1, len(values) - 1)
    fraction = index - lower

    return values[lower] * (1 - fraction) + values[upper] * fraction


def main():
    if not DATA_FILE.exists():
        print(f"ERROR: File not found: {DATA_FILE}")
        return

    total_trades = 0
    buy_volume = 0.0
    sell_volume = 0.0
    buy_quote = 0.0
    sell_quote = 0.0
    quantities = []
    minute_flow = defaultdict(lambda: [0.0, 0.0])

    first_time = None
    last_time = None

    with DATA_FILE.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for trade in reader:
            total_trades += 1

            price = float(trade["price"])
            quantity = float(trade["quantity"])
            quote_quantity = price * quantity
            side = trade["aggressor_side"].strip().upper()

            timestamp = datetime.fromisoformat(
                trade["timestamp"].replace("Z", "+00:00")
            )

            if first_time is None:
                first_time = timestamp
            last_time = timestamp

            quantities.append(quantity)

            minute = timestamp.replace(second=0, microsecond=0)

            if side == "BUY":
                buy_volume += quantity
                buy_quote += quote_quantity
                minute_flow[minute][0] += quantity

            elif side == "SELL":
                sell_volume += quantity
                sell_quote += quote_quantity
                minute_flow[minute][1] += quantity

    total_volume = buy_volume + sell_volume
    total_quote = buy_quote + sell_quote

    if total_volume > 0:
        imbalance = (buy_volume - sell_volume) / total_volume
    else:
        imbalance = 0.0

    minute_imbalances = []

    for buy, sell in minute_flow.values():
        total = buy + sell

        if total > 0:
            minute_imbalances.append((buy - sell) / total)

    print("\n========== BTCUSDT TRADE-FLOW REPORT ==========")
    print(f"Total aggregate trades: {total_trades}")
    print(f"Recording start: {first_time}")
    print(f"Recording end:   {last_time}")

    if first_time and last_time:
        duration = (last_time - first_time).total_seconds()
        print(f"Duration: {duration / 60:.2f} minutes")

    print("\n--- Aggressor Volume ---")
    print(f"Aggressive BUY volume:  {buy_volume:.6f} BTC")
    print(f"Aggressive SELL volume: {sell_volume:.6f} BTC")
    print(f"Total traded volume:    {total_volume:.6f} BTC")
    print(f"Total quote volume:     {total_quote:.2f} USDT")

    print("\n--- Trade-Flow Imbalance ---")
    print(f"Overall imbalance: {imbalance:.6f}")
    print(f"Average minute imbalance: "
          f"{statistics.mean(minute_imbalances):.6f}"
          if minute_imbalances else "Average minute imbalance: N/A")

    print("\n--- Aggregate Trade Size ---")
    print(f"Median quantity: {percentile(quantities, 50):.8f} BTC")
    print(f"90th percentile: {percentile(quantities, 90):.8f} BTC")
    print(f"95th percentile: {percentile(quantities, 95):.8f} BTC")
    print(f"Maximum quantity: {max(quantities):.8f} BTC"
          if quantities else "Maximum quantity: N/A")

    print("\n==============================================")
    print("BUY means buyer was the aggressor.")
    print("SELL means seller was the aggressor.")
    print("This is market flow, not our own order fills.")


if __name__ == "__main__":
    main()
