# Problem 3 – Adversarial Market-Making Agent

**Candidate Name:** Anusha R  
**Institution & Roll Identifier:** Madras Institute of Technology, Anna University | 2023503030  
**GitHub Repository Link:** https://github.com/AnushaRavi05/Yubi  
**Target Commit Hash:** `1defbe0d97b8429c94bb44ece261123151ea2214`

## 1. Problem Definition

Market makers place buy (bid) and sell (ask) quotes to capture spreads. Informed traders may execute only when prices favor them, creating adverse selection. The objective is to develop an agent that balances profitability, inventory risk, execution quality, and resilience against toxic order flow and competing market makers.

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
| 7 | V5 adaptive strategy | Combine fair value, inventory, uncertainty, and toxicity controls |
| 8 | V6 competition experiments | Test whether undercutting improves market share |
| 9 | BTCUSDT market-data analysis | Compare simulator assumptions with observed market flow |
| 10 | Read-only Testnet paper controller | Exercise quote generation using live public market data without submitting orders |

V5 (`final`) remains the default strategy. Experiments showed that aggressive undercutting could increase execution share while reducing profitability.

## 3. User Interface Design

- **CLI:** Supports strategy execution, simulation, configuration, and calibration.
- **Live Market Dashboard:** Displays simulator information and live BTCUSDT public market data at `http://127.0.0.1:4173`.
- **Paper Controller:** Displays market observations, proposed quotes, virtual fills, inventory, fees, and PnL without submitting exchange orders.

## 4. System Architecture & Technical Approach

### Architectural Execution Flow

```text
             MARKET DATA
                  |
          +-------+-------+
          |               |
     Simulation       Live Public
      Market Data     Market Data
          |               |
          +-------+-------+
                  |
                  v
           MARKET STATE
              BUILDER
                  |
                  v
         FAIR VALUE ESTIMATION
          (Kalman / Imbalance)
                  |
                  v
         MARKET-MAKING AGENT
              (V5 Final)
                  |
                  v
           QUOTE GENERATION
            (Bid / Ask)
                  |
                  v
           RISK MANAGEMENT
          (Limits / Invariants)
                  |
                  v
           EXECUTION ENGINE
                  |
          +-------+-------+
          |               |
      Simulation      Paper Trading
          |               |
          +-------+-------+
                  |
                  v
          INVENTORY AND PnL
                  |
                  v
          PERFORMANCE METRICS
                  |
                  v
          DASHBOARD / REPORTS
```

The Kalman model estimates fair value; inventory skew adjusts quotes to control exposure; adaptive spreads respond to uncertainty and flow intensity. Toxicity and competition logic evaluate adverse selection and quote competitiveness.

The simulator uses integer price ticks, lot quantities, price-time-priority matching, and explicit cash, inventory, fee, and PnL accounting. The paper adapter uses `Decimal` arithmetic and exchange filters for price and quantity validation.

## 5. Invariants, Concurrency & Edge Conditions

| Invariant | Enforcement |
|---|---|
| Position and order-size limits | Risk manager |
| Valid exchange tick and quantity increments | Exchange-filter validation |
| Minimum quantity and notional | Testnet preflight checks |
| No naked Spot short exposure | Testnet risk gate |
| Trading disabled in paper mode | Configuration and submission-blocking tests |
| Accurate accounting and matching | Simulator test suite |

Additional tests cover cancellation, partial fills, inventory limits, and risk-gate failures. A previously recorded local test run passed **777 tests**; this count must be reconfirmed against the submitted commit.

## 6. Empirical Benchmarks & Performance Metrics

Held-out competition results:

| Scenario | V5 PnL | Sharpe |
|---|---:|---:|
| Tuned competitor | 4.84 [4.02, 5.67] | 1.85 [1.52, 2.21] |
| V5 competitor | 6.92 [6.03, 7.79] | 2.51 [2.14, 2.88] |
| Tight V1 competitor | 0.50 [-0.48, 1.45] | 0.29 [-0.07, 0.67] |

The tight-competitor result does not establish statistically positive performance. A BTCUSDT realism study processed 1,729,771 aggregate trades. Historical paper calibration showed losses after assumed 0.1% fees per fill; simulation results do not establish live profitability.

## 7. Trade-Off Analysis & Scalability Limits

Wider spreads reduce adverse-selection exposure but may lose executions. Inventory skew controls directional risk but can reduce spread capture. Simulation enables repeatable testing but cannot fully model queue priority, hidden liquidity, latency, partial fills, or market impact.

A stale fair-value estimate was identified in the paper controller. Market movements could leave the estimate behind, causing the risk gate to reject quotes. This remains an outstanding limitation unless a correction is implemented and verified.

The provisional conversion is `0.00002 BTC` per simulator lot, with an assumed 0.1% fee. At 10× scale, order-book processing and synchronous logging may become bottlenecks. Proposed improvements include optimized price-level indexes, asynchronous processing, and batched logging.

The paper controller uses public market data and virtual fills only. It does not submit real exchange orders. Paper results are not evidence of live trading readiness or profitability.

## 8. AI Assistance Audit Log

ChatGPT (GPT-6) and Claude (Anthropic) assisted with technical discussion, code review, debugging, test planning, and documentation.

AI-assisted review helped identify the stale fair-value issue: an outdated estimate could cause market-relative quotes to fail risk validation. This limitation and the provisional lot conversion are documented rather than presented as resolved features. Implementation decisions were evaluated against repository code and tests.
