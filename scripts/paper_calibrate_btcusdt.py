
"""BTCUSDT candle-based paper calibration and P&L breakdown.

Approximate historical paper simulation only.
No Binance connection and no order placement.
"""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

DATA_FILE = ROOT / "data" / "calibration" / "BTCUSDT_1m.csv"
OUTPUT_FILE = ROOT / "data" / "calibration" / "BTCUSDT_paper_results.csv"
TRADE_FILE = ROOT / "data" / "calibration" / "BTCUSDT_paper_trades.csv"

STARTING_CASH = 10_000.0
ORDER_SIZE_BTC = 0.0005
MAX_POSITION_BTC = 0.001
FEE_RATE = 0.001  # 0.10% per fill

SPREADS_BPS = [20, 30, 40, 50, 60]


def load_candles(path):
    candles = []

    with path.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        required = {"open_time", "open", "high", "low", "close"}
        missing = required - set(reader.fieldnames or [])

        if missing:
            raise ValueError(f"CSV missing columns: {sorted(missing)}")

        for row in reader:
            candles.append({
                "open_time": row["open_time"],
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
            })

    if len(candles) < 2:
        raise ValueError("At least 2 candles are required.")

    return candles


def run_backtest(candles, spread_bps):
    cash = STARTING_CASH
    inventory = 0.0
    average_cost = 0.0

    total_fees = 0.0
    realized_gross_pnl = 0.0

    buy_fills = 0
    sell_fills = 0
    ambiguous_bars = 0
    trade_rows = []

    equity_peak = STARTING_CASH
    max_drawdown = 0.0

    half_spread = spread_bps / 2 / 10_000

    for i in range(1, len(candles)):
        reference_price = candles[i - 1]["close"]
        candle = candles[i]

        bid_price = reference_price * (1 - half_spread)
        ask_price = reference_price * (1 + half_spread)

        bid_touched = candle["low"] <= bid_price
        ask_touched = candle["high"] >= ask_price

        if bid_touched and ask_touched:
            # OHLC data cannot identify which quote was hit first.
            ambiguous_bars += 1

        elif bid_touched and inventory + ORDER_SIZE_BTC <= MAX_POSITION_BTC:
            quantity = ORDER_SIZE_BTC
            fee = bid_price * quantity * FEE_RATE

            # Update weighted-average entry price.
            new_inventory = inventory + quantity

            average_cost = (
                average_cost * inventory
                + bid_price * quantity
            ) / new_inventory

            cash -= bid_price * quantity + fee
            inventory = new_inventory

            total_fees += fee
            buy_fills += 1

            trade_rows.append({
                "time": candle["open_time"],
                "side": "BUY",
                "price": bid_price,
                "quantity_btc": quantity,
                "fee_usdt": fee,
                "realized_gross_pnl_usdt": 0.0,
                "average_cost_after": average_cost,
                "cash_after": cash,
                "inventory_after_btc": inventory,
                "candle_close": candle["close"],
            })

        elif ask_touched and inventory >= ORDER_SIZE_BTC:
            quantity = ORDER_SIZE_BTC
            fee = ask_price * quantity * FEE_RATE

            # Gross realized P&L excludes fees.
            gross_pnl = (ask_price - average_cost) * quantity
            realized_gross_pnl += gross_pnl

            cash += ask_price * quantity - fee
            inventory -= quantity

            if inventory < 1e-12:
                inventory = 0.0
                average_cost = 0.0

            total_fees += fee
            sell_fills += 1

            trade_rows.append({
                "time": candle["open_time"],
                "side": "SELL",
                "price": ask_price,
                "quantity_btc": quantity,
                "fee_usdt": fee,
                "realized_gross_pnl_usdt": gross_pnl,
                "average_cost_after": average_cost,
                "cash_after": cash,
                "inventory_after_btc": inventory,
                "candle_close": candle["close"],
            })

        # Mark account equity at candle close.
        equity = cash + inventory * candle["close"]

        equity_peak = max(equity_peak, equity)

        if equity_peak > 0:
            drawdown = (equity_peak - equity) / equity_peak * 100
        else:
            drawdown = 0.0

        max_drawdown = max(max_drawdown, drawdown)

    final_price = candles[-1]["close"]

    unrealized_gross_pnl = (
        (final_price - average_cost) * inventory
        if inventory > 0
        else 0.0
    )

    final_equity = cash + inventory * final_price
    net_pnl = final_equity - STARTING_CASH

    # P&L decomposition:
    # realized gross + unrealized gross - all fees = net P&L
    calculated_net_pnl = (
        realized_gross_pnl
        + unrealized_gross_pnl
        - total_fees
    )

    reconciliation_difference = net_pnl - calculated_net_pnl

    return {
        "spread_bps": spread_bps,
        "buy_fills": buy_fills,
        "sell_fills": sell_fills,
        "total_fills": buy_fills + sell_fills,
        "ambiguous_bars_skipped": ambiguous_bars,
        "realized_gross_pnl_usdt": realized_gross_pnl,
        "unrealized_gross_pnl_usdt": unrealized_gross_pnl,
        "fees_usdt": total_fees,
        "net_pnl_usdt": net_pnl,
        "calculated_net_pnl_usdt": calculated_net_pnl,
        "reconciliation_difference_usdt": reconciliation_difference,
        "final_inventory_btc": inventory,
        "average_cost_usdt": average_cost,
        "final_price_usdt": final_price,
        "final_equity_usdt": final_equity,
        "max_drawdown_pct": max_drawdown,
        "trade_rows": trade_rows,
    }


def save_summary(results):
    fields = [
        "spread_bps",
        "buy_fills",
        "sell_fills",
        "total_fills",
        "ambiguous_bars_skipped",
        "realized_gross_pnl_usdt",
        "unrealized_gross_pnl_usdt",
        "fees_usdt",
        "net_pnl_usdt",
        "calculated_net_pnl_usdt",
        "reconciliation_difference_usdt",
        "final_inventory_btc",
        "average_cost_usdt",
        "final_price_usdt",
        "final_equity_usdt",
        "max_drawdown_pct",
    ]

    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for result in results:
            writer.writerow({field: result[field] for field in fields})


def save_trades(results):
    fields = [
        "spread_bps",
        "time",
        "side",
        "price",
        "quantity_btc",
        "fee_usdt",
        "realized_gross_pnl_usdt",
        "average_cost_after",
        "cash_after",
        "inventory_after_btc",
        "candle_close",
    ]

    with TRADE_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for result in results:
            for trade in result["trade_rows"]:
                writer.writerow({
                    "spread_bps": result["spread_bps"],
                    **trade,
                })


def main():
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_FILE}")

    candles = load_candles(DATA_FILE)

    results = [
        run_backtest(candles, spread)
        for spread in SPREADS_BPS
    ]

    save_summary(results)
    save_trades(results)

    print()
    print("BTCUSDT paper calibration — P&L breakdown")
    print("-" * 75)
    print(f"Candles: {len(candles):,}")
    print(f"Starting cash: ${STARTING_CASH:,.2f}")
    print(f"Order size: {ORDER_SIZE_BTC} BTC")
    print(f"Maximum inventory: {MAX_POSITION_BTC} BTC")
    print(f"Fee assumption: {FEE_RATE * 100:.2f}% per fill")
    print()

    for result in results:
        print(f"Spread: {result['spread_bps']} bps")
        print(
            f"  Buys / sells: "
            f"{result['buy_fills']} / {result['sell_fills']}"
        )
        print(
            f"  Realized gross P&L: "
            f"${result['realized_gross_pnl_usdt']:.4f}"
        )
        print(
            f"  Unrealized gross P&L: "
            f"${result['unrealized_gross_pnl_usdt']:.4f}"
        )
        print(
            f"  Fees paid: "
            f"${result['fees_usdt']:.4f}"
        )
        print(
            f"  Net P&L: "
            f"${result['net_pnl_usdt']:.4f}"
        )
        print(
            f"  P&L reconciliation difference: "
            f"${result['reconciliation_difference_usdt']:.8f}"
        )
        print(
            f"  Ending inventory: "
            f"{result['final_inventory_btc']:.8f} BTC"
        )
        print(
            f"  Maximum drawdown: "
            f"{result['max_drawdown_pct']:.3f}%"
        )
        print()

    print(f"Summary saved: {OUTPUT_FILE}")
    print(f"Trade details saved: {TRADE_FILE}")
    print("Paper simulation only. No orders were placed.")


if __name__ == "__main__":
    main()
