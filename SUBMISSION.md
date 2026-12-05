# Problem 3 – Adversarial Market-Making Agent

**Candidate Name:** Anusha R

**Institution & Roll Identifier:** Madras Institute of Technology, Anna University | 2023503030

**GitHub Repository Link:** https://github.com/AnushaRavi05/Yubi

**Target Commit Hash:** f457f95e85c22cb25b5127fed5519795481d745b

## 1. Problem Definition

A market maker continuously places buy (bid) and sell (ask) quotes to capture the spread. However, informed traders may trade only when the quoted price is favorable to them. This creates adverse selection and can turn apparent spread earnings into losses.

The challenge is to generate competitive quotes, manage inventory, reduce exposure to toxic order flow and remain resilient under changing market conditions and competition.

## 2. Solution Approach with Use Case

I developed the agent incrementally, testing each strategy against baseline and competing market makers.

| Step | What I built | Why |
|---|---|---|
| 1 | Market simulator and baseline agent | Establish a repeatable evaluation environment |
| 2 | Inventory-aware quoting | Reduce excessive directional exposure |
| 3 | Kalman-based fair-value estimation | Respond to information in order flow |
| 4 | Fill-based toxicity experiments | Investigate adverse-selection signals |
| 5 | Adaptive spread and flow-intensity logic | Adjust quotes to market activity |
| 6 | Competing market-maker scenarios | Measure execution share against rivals |
| 7 | V5 adaptive strategy | Combine fair value, inventory, uncertainty and toxicity controls |
| 8 | V6 competition experiments | Test whether undercutting improves market share |
| 9 | BTCUSDT market-data analysis | Compare simulator assumptions with observed market flow |
| 10 | Read-only Testnet paper controller | Exercise quote generation using live public market data without submitting orders |

**Final choice:** V5 (`final`) remained the default. Experiments showed that aggressive undercutting could increase execution share while reducing profitability.

## 3. User Interface Design

The project provides a command-line interface, configuration files, experiment scripts and generated reports. The paper controller displays market data, proposed quotes, simulated fills, fees, inventory and marked PnL. It operates in read-only mode and does not submit exchange orders.

## 4. System Architecture & Technical Approach

The architecture separates strategy, market simulation, order matching, accounting, risk management and exchange market-data access.

| Component | What it does |
|---|---|
| Kalman fair value | Estimates fair value from market observations |
| Inventory skew | Adjusts quotes according to current inventory |
| Adaptive spread | Uses uncertainty and flow intensity to adjust quote distance |
| Toxicity logic | Widens quotes when fills indicate adverse selection |
| Competition logic | Evaluates quote competitiveness against rival makers |
| Risk manager | Enforces position, order-size and exposure limits |

The simulator uses integer price ticks and lot quantities. The matching engine uses price-time priority, while accounting tracks cash, inventory, fees and PnL. The paper adapter uses `Decimal` arithmetic and exchange filters for price and quantity validation.

## 5. Invariants, Concurrency & Edge Conditions

| Invariant | Enforcement |
|---|---|
| Position and order-size limits | Risk manager |
| Valid exchange tick and quantity increments | Exchange-filter validation |
| Minimum quantity and notional | Testnet preflight checks |
| No naked Spot short exposure | Testnet risk gate |
| Trading disabled in paper mode | Configuration and submission-blocking tests |
| Accurate accounting and matching | Simulator test suite |

The system also tests cancellation, partial fills, inventory limits, market conditions and risk-gate failures. The full local test suite passed **777 tests**.

## 6. Empirical Benchmarks & Performance Metrics

Held-out competition experiments produced the following results:

| Scenario | V5 PnL | Sharpe |
|---|---:|---:|
| Against tuned competitor | 4.84 [4.02, 5.67] | 1.85 [1.52, 2.21] |
| Against V5 competitor | 6.92 [6.03, 7.79] | 2.51 [2.14, 2.88] |
| Against tight V1 competitor | 0.50 [-0.48, 1.45] | 0.29 [-0.07, 0.67] |

The tight-competitor result does not establish positive performance statistically.

The BTCUSDT realism study processed 1,729,771 aggregate trades and compared observed order-flow characteristics with simulator assumptions. Historical paper calibration showed losses after assumed 0.1% fees per fill. Therefore, simulation performance is not evidence of live profitability.

Validation: 777 tests passed; repository CI checks passed; Docker image build succeeded; Testnet preflight and order-blocking checks passed.

## 7. Trade-Off Analysis & Scalability Limits

- **Adaptive spreads:** Wider quotes reduce adverse-selection exposure but can lose executions to tighter competitors.
- **Inventory control:** Skew reduces inventory risk but may reduce spread capture.
- **Simulation:** Enables repeatable experiments but cannot fully reproduce real queue priority, latency and market impact.
- **Competition:** Undercutting can increase market share while reducing PnL.
- **Paper execution:** The fill model is an approximation and does not guarantee actual exchange fills.

At higher throughput, order-book operations, market-data processing and synchronous logging may become bottlenecks. Future improvements include optimized price-level indexes, asynchronous event processing and batched logging.

## 8. AI Assistance Audit Log

ChatGPT (GPT-6) and Claude (Anthropic) were used for development assistance, including technical discussion, code review, debugging, test planning and documentation.

One issue identified during review was the use of a stale fair-value estimate in the paper controller. As market prices moved, the estimate could remain behind, causing the risk gate to reject quotes that were too far from the market. This was identified as a correction required before treating the paper controller as a reliable evaluation tool.

A provisional conversion between simulator lots and BTC was also identified as an assumption requiring calibration.
