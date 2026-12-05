
"""Calculate BTCUSDT market statistics for V5 calibration."""

import csv
import math
import statistics
from pathlib import Path

DATA_FILE = Path("data/calibration/BTCUSDT_1m.csv")


def percentile(values, percentage):
    ordered = sorted(values)
    if not ordered:
        return 0.0

    index = (len(ordered) - 1) * percentage / 100
    lower = math.floor(index)
    upper = math.ceil(index)

    if lower == upper:
        return ordered[lower]

    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def main():
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_FILE}")

    with DATA_FILE.open("r", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    if len(rows) < 100:
        raise ValueError("Not enough candles for calibration")

    closes = [float(row["close"]) for row in rows]
    highs = [float(row["high"]) for row in rows]
    lows = [float(row["low"]) for row in rows]
    volumes = [float(row["volume"]) for row in rows]
    quote_volumes = [float(row["quote_volume"]) for row in rows]
    trades = [int(row["trade_count"]) for row in rows]
    taker_buys = [
        float(row["taker_buy_base_volume"]) for row in rows
    ]

    if any(price <= 0 for price in closes):
        raise ValueError("Invalid closing price in dataset")

    returns = [
        math.log(closes[i] / closes[i - 1])
        for i in range(1, len(closes))
    ]

    abs_returns_bps = [abs(r) * 10_000 for r in returns]

    sigma_1m = statistics.stdev(returns)
    sigma_1h = sigma_1m * math.sqrt(60)
    sigma_24h = sigma_1m * math.sqrt(1440)

    ranges_bps = [
        (high - low) / ((high + low) / 2) * 10_000
        for high, low in zip(highs, lows)
    ]

    taker_imbalances = [
        (2 * buy - volume) / volume
        for buy, volume in zip(taker_buys, volumes)
        if volume > 0
    ]

    total_volume = sum(volumes)
    total_taker_buy = sum(taker_buys)

    overall_imbalance = (
        (2 * total_taker_buy - total_volume) / total_volume
        if total_volume > 0 else 0
    )

    print("\n========== BTCUSDT CALIBRATION REPORT ==========")
    print("Candles:", len(rows))
    print("First candle:", rows[0]["open_time"])
    print("Last candle:", rows[-1]["open_time"])
    print("Latest close: $", round(closes[-1], 2))

    print("\n--- Volatility ---")
    print("1-minute volatility (bps):", round(sigma_1m * 10_000, 4))
    print("1-hour volatility (bps):", round(sigma_1h * 10_000, 2))
    print("24-hour volatility (bps):", round(sigma_24h * 10_000, 2))
    print("Median absolute 1m return (bps):", round(percentile(abs_returns_bps, 50), 4))
    print("95th percentile absolute 1m return (bps):", round(percentile(abs_returns_bps, 95), 4))

    print("\n--- Candle Range (NOT bid-ask spread) ---")
    print("Median high-low range (bps):", round(percentile(ranges_bps, 50), 4))
    print("95th percentile high-low range (bps):", round(percentile(ranges_bps, 95), 4))

    print("\n--- Trading Activity ---")
    print("Average BTC volume per minute:", round(statistics.mean(volumes), 5))
    print("Average USDT volume per minute:", round(statistics.mean(quote_volumes), 2))
    print("Average trades per minute:", round(statistics.mean(trades), 2))

    print("\n--- Taker Flow ---")
    print("Overall taker-buy imbalance:", round(overall_imbalance, 5))
    print("Average minute taker imbalance:", round(statistics.mean(taker_imbalances), 5))
    print("Taker imbalance standard deviation:", round(statistics.stdev(taker_imbalances), 5))

    print("\n================================================")
    print("Note: Candle data cannot measure actual bid-ask spread,")
    print("queue position, order-book depth or fill-level toxicity.")


if __name__ == "__main__":
    main()
