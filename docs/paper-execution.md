# Read-only V5 paper execution

## Run

From the repository root in Windows PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m mm.paper_controller --duration 60 --interval 2
```

The default duration is 60 seconds and the polling interval is 2 seconds. Output is newline-delimited
JSON containing the market snapshot, V5 fair value and spread, virtual quote state, fills, assumed
fees, inventory, and marked PnL.

## Safety boundary

The controller constructs the Testnet client with empty credentials and uses only `ping`,
`exchange_filters`, and `market_ticker`. It does not call `account`, `open_orders`,
`place_limit_order`, or `cancel_order`. All order state is held in process memory.

## Units and assumptions

- Strategy prices use the repository's integer tick unit; the exchange tick size is checked against
  `config/default.toml` before running.
- Strategy size is in simulator lots. The demo maps one simulator lot to `0.00002 BTC` solely as a
  provisional paper-size convention. This is not an exchange-calibrated conversion.
- Paper fees are assumed to be 0.1% of notional. This is a conservative demonstration input, not a
  statement of the user's actual exchange fee tier.
- The public `bookTicker` midpoint is used as the observation's reference-price proxy because that
  endpoint does not provide the last trade price.
- A virtual order is marked filled only when the opposite top-of-book price trades through it. The
  proxy assumes a full fill and does not model queue priority, hidden liquidity, latency, partial
  fills, or market impact.
- Spot sells are limited to existing virtual BTC inventory; naked shorts are blocked. The paper
  controller also enforces the configured simulator position/order-size limits, a $25 per-order
  notional cap, and a $5 paper-session loss stop.

## Interpreting results

This is an execution-architecture demonstration, not a realistic exchange backtest. The touch-through
fill proxy can overstate fill probability. Marked PnL is not evidence of profitability. The separate
BTCUSDT historical paper calibration in this repository showed losses after fees, so no live-profit
claim should be made from this demo.
