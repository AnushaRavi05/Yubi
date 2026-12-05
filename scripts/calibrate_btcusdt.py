
import csv
import json
import statistics
from pathlib import Path
from datetime import datetime

DATA_DIR = Path("data/calibration")
OUTPUT_FILE = DATA_DIR / "BTCUSDT_calibration_report.json"


def read_csv(filename):
    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Missing dataset: {path}")

    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def percentile(values, percent):
    if not values:
        return 0.0

    values = sorted(values)
    position = (len(values) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    fraction = position - lower

    return values[lower] * (1 - fraction) + values[upper] * fraction


def safe_mean(values):
    return statistics.mean(values) if values else 0.0


def main():
    print("Loading BTCUSDT calibration datasets...")

    candles = read_csv("BTCUSDT_1m.csv")
    book = read_csv("BTCUSDT_book.csv")
    trades = read_csv("BTCUSDT_trades.csv")

    # ---------------- Candles ----------------

    closes = [float(row["close"]) for row in candles]
    returns_bps = []

    for previous, current in zip(closes, closes[1:]):
        if previous > 0:
            returns_bps.append(
                (current - previous) / previous * 10000
            )

    absolute_returns = [abs(value) for value in returns_bps]

    candle_ranges_bps = []

    for row in candles:
        close = float(row["close"])

        if close > 0:
            candle_ranges_bps.append(
                (float(row["high"]) - float(row["low"]))
                / close * 10000
            )

    # ---------------- Order book ----------------

    spreads = [float(row["spread"]) for row in book]
    spreads_bps = [float(row["spread_bps"]) for row in book]
    bid_depth = [float(row["bid_depth_5"]) for row in book]
    ask_depth = [float(row["ask_depth_5"]) for row in book]
    book_imbalance = [float(row["imbalance_5"]) for row in book]

    combined_depth = [
        bid + ask
        for bid, ask in zip(bid_depth, ask_depth)
    ]

    # ---------------- Aggregate trades ----------------

    buy_volume = 0.0
    sell_volume = 0.0
    quote_volume = 0.0
    trade_sizes = []

    minute_flow = {}

    for row in trades:
        quantity = float(row["quantity"])
        quote_quantity = float(row["quote_quantity"])
        side = row["aggressor_side"].strip().upper()

        trade_sizes.append(quantity)
        quote_volume += quote_quantity

        timestamp = datetime.fromisoformat(
            row["timestamp"].replace("Z", "+00:00")
        )
        minute = timestamp.strftime("%Y-%m-%d %H:%M")

        if minute not in minute_flow:
            minute_flow[minute] = {"buy": 0.0, "sell": 0.0}

        if side == "BUY":
            buy_volume += quantity
            minute_flow[minute]["buy"] += quantity

        elif side == "SELL":
            sell_volume += quantity
            minute_flow[minute]["sell"] += quantity

    total_volume = buy_volume + sell_volume

    overall_imbalance = (
        (buy_volume - sell_volume) / total_volume
        if total_volume > 0
        else 0.0
    )

    minute_imbalances = []

    for flow in minute_flow.values():
        total = flow["buy"] + flow["sell"]

        if total > 0:
            minute_imbalances.append(
                (flow["buy"] - flow["sell"]) / total
            )

    # ---------------- Report ----------------

    report = {
        "symbol": "BTCUSDT",
        "generated_at": datetime.now().isoformat(),
        "dataset_counts": {
            "candles_1m": len(candles),
            "order_book_snapshots": len(book),
            "aggregate_trades": len(trades),
        },
        "market_price": {
            "latest_close_usdt": closes[-1] if closes else 0.0,
        },
        "volatility": {
            "median_abs_1m_return_bps": percentile(
                absolute_returns, 50
            ),
            "p95_abs_1m_return_bps": percentile(
                absolute_returns, 95
            ),
            "median_candle_range_bps": percentile(
                candle_ranges_bps, 50
            ),
            "p95_candle_range_bps": percentile(
                candle_ranges_bps, 95
            ),
        },
        "order_book": {
            "median_spread_usdt": percentile(spreads, 50),
            "p95_spread_usdt": percentile(spreads, 95),
            "median_spread_bps": percentile(spreads_bps, 50),
            "p95_spread_bps": percentile(spreads_bps, 95),
            "median_bid_depth_5_btc": percentile(
                bid_depth, 50
            ),
            "median_ask_depth_5_btc": percentile(
                ask_depth, 50
            ),
            "median_combined_depth_5_btc": percentile(
                combined_depth, 50
            ),
            "median_imbalance_5": percentile(
                book_imbalance, 50
            ),
        },
        "trade_flow": {
            "aggressive_buy_btc": buy_volume,
            "aggressive_sell_btc": sell_volume,
            "total_volume_btc": total_volume,
            "total_quote_volume_usdt": quote_volume,
            "overall_imbalance": overall_imbalance,
            "average_minute_imbalance": safe_mean(
                minute_imbalances
            ),
            "median_trade_size_btc": percentile(
                trade_sizes, 50
            ),
            "p95_trade_size_btc": percentile(
                trade_sizes, 95
            ),
        },
    }

    OUTPUT_FILE.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    print("\n========== BTCUSDT CALIBRATION REPORT ==========")
    print(json.dumps(report, indent=4))
    print("\nReport saved to:")
    print(OUTPUT_FILE.resolve())
    print("\nNo orders were placed.")


if __name__ == "__main__":
    main()
