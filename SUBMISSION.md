**Submission Header:** Problem 3 – Adversarial Market-Making Agent

**Candidate Name:** Ajoy Mathew

**Institution & Roll Identifier:** IIT Madras | CS23B101

**GitHub Repository Link:** https://github.com/ajoymathew07/adversarial-market-making-agent

**Target Commit Hash:** 0de799a07f251e1fe0aaf6c41508e8c7cc6c0735

<!-- Strict limit: 800 words for the sections below. -->

## 1. Problem Definition

A market maker shows a bid and an ask and earns the gap when people trade with it. With most traders that gap is profit. Informed traders know where the price is heading and trade only when my quote is wrong, so they cost money: adverse selection.

The job: earn the spread, lose little to informed traders, stay within inventory limits, and hold up when conditions change or a rival competes.

## 2. Solution Approach with Use Case

I built the market, then improved the agent one idea at a time. Each idea was tuned on seeds 0–29 and had to beat a tuned control.

| Step | What I did | Why | Result (base) |
|---|---|---|---|
| 1 | Built the market: hidden value, ordinary and informed traders, order book, risk gate | No data; replayed trades can't react to quotes | Know who was informed |
| 2 | v0: fixed quotes around the last trade | Baseline | At the position limit 34% of the time |
| 3 | v1: skew quotes against inventory (Avellaneda–Stoikov) | Get out of positions | Never at the limit; Sharpe 0.18 |
| 4 | v2: Kalman fair value from order flow | The last trade lags the true value | Sharpe 1.10 |
| 5 | Estimated taker behaviour from own fills | Remove leaked simulator parameters | Honest estimates |
| 6 | Compared the market with a day of BTCUSDT trades | Check realism | Stress scenarios for bursty flow and fat tails |
| 7 | v3: widen after losing fills | Dodge informed traders | No gain; a 4-tick base spread did: 3.23 |
| 8 | v4: adapt to busier markets | Flow rate varies | Small gain on dev, flat held-out |
| 9 | Added a rival maker | The tournament has rivals | A tighter rival takes most flow |
| 10 | v5: tune everything jointly for worst-case Sharpe | Settings interact | 4.61, half the drawdown, ~13% less PnL |
| 11 | v6: undercut when losing volume | Win flow back | Loses money; v5 stays final |

## 3. User Interface Design

No GUI: a CLI driven by one commented config file. `make run` prints a row per condition and writes a report, CSV and four plots.

## 4. System Architecture & Technical Approach

**Market.** The true value V is a hidden random walk. Ordinary traders take a quote d ticks from V with probability e^(−kd). Informed traders see V ten steps ahead.

| Final agent (v5) | What it does |
|---|---|
| Kalman filter | Unexpected buying means V is higher |
| Inventory skew | Shifts both quotes 0.2 ticks per lot held |
| Spread | 5 ticks, wider after losing fills |
| Flow intensity | Adapts to busier or quieter markets |

- **Order book:** a FIFO queue per price plus a sorted price list, for exact price-time priority.
- **Invariant monitor:** checks only what changed each step, so O(n) per episode instead of O(n²).

## 5. Invariants, Concurrency & Edge Conditions

| Invariant | Enforced by |
|---|---|
| Position limit, sane sizes and prices | `apply_gate`, the only path to the book |
| No self-cross, no crossing a rival | The gate rejects the quote |
| No double fills, PnL reconciles, book never crossed | Monitor after every step; halts on violation |
| Determinism | Seeded generators; CI compares digests |

Episodes are single-threaded and share nothing, so nothing races. Tests cover price bands, partial fills, FIFO ties, tampered cash, a pinned agent and rivals.

## 6. Empirical Benchmarks & Performance Metrics

Final agent (v5), held-out seeds 1000–1029, 2000 steps, tick 0.01, limit 50 lots, 15% informed (40% toxic). PnL in price units.

| Condition | Sharpe | PnL | Max drawdown |
|---|---|---|---|
| no_informed | 4.27 | 12.27 | 1.94 |
| base | 4.61 | 14.37 | 1.86 |
| toxic | 5.19 | 17.17 | 1.82 |
| uniform_takers | 2.46 | 6.83 | 2.13 |
| heavy_tail_takers | 4.41 | 14.03 | 1.88 |
| bursty_takers | 4.37 | 13.81 | 2.16 |
| heavy_tail_sizes | 3.48 | 10.91 | 2.16 |
| fat_tail_value | 4.72 | 14.68 | 1.73 |
| realistic_mix | 3.01 | 9.30 | 2.23 |
| vs_v1 | 0.29 | 0.50 | 2.86 |
| vs_tuned | 1.85 | 4.84 | 2.18 |
| vs_competitive | 2.51 | 6.92 | 2.14 |

- Sharpe beats v1 and v2-tuned significantly in every condition.
- Worst-case Sharpe: 4.23 dev, 4.27 held-out: no overfitting.
- `make run`: under 80 s cold on a 4-core CI runner (limit 180 s); ~75,000 steps/s (Apple M5).

## 7. Trade-Off Analysis & Scalability Limits

- **Simulation over replayed data:** the simulated market is simpler than a real one, so results may look better than they would live. I checked it against BTCUSDT trades and tested on unseen fill shapes, bursty flow and fat tails.
- **Discrete steps over event time:** deterministic and testable, but no latency races within a step.
- **Kalman and skew over ML:** derivable and hard to overfit, but may leave edge.
- **Worst-case Sharpe over PnL:** steadier, ~13% less profit.

## 8. AI Assistance Audit Log

Claude Code (Claude Opus 5.5) wrote code via subagents; I settled designs and reviewed every PR.

- **Leaked parameters.** The agent got the simulator's true parameters, making v2 right by construction. I asked how a real maker could know them. Fix: estimate from training seeds.
- **Wrong toxicity score.** v3 marked fills against a fair value the fill itself moves, so markets without informed traders looked most toxic. A detection check caught it.

Full log: `docs/ai_audit_log.md`.
