# Problem 3 – Adversarial Market-Making Agent

**Candidate Name:** Anusha R

**Institution & Roll Identifier:** Madras Institute of Technology, Anna University | 2023503030

**GitHub Repository Link:** https://github.com/AnushaRavi05/Yubi

**Target commit Hash:** 1defbe0d97b8429c94bb44ece261123151ea2214

## 1. Problem Definition

A market maker continuously places buy (bid) and sell (ask) quotes to capture the spread. However, informed traders may trade only when the quoted price is favorable to them. This creates adverse selection and can turn apparent spread earnings into losses.

The challenge is to generate competitive quotes, manage inventory, reduce exposure to toxic order flow, and remain resilient under changing market conditions and competition.

The objective is to develop a market-making agent that balances profitability, execution quality, inventory risk, and robustness across different market scenarios.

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

**Final choice:** V5 (`final`) remained the default strategy. Experiments showed that aggressive undercutting could increase execution share while reducing profitability.

The system supports multiple agents, including naive, skew, Kalman, toxicity-aware, adaptive, final, competitive, and calibration strategies.

## 3. User Interface Design

The project provides three interaction interfaces:

**Command-line interface**

Supports strategy execution, simulation, configuration, calibration, and experiment workflows.

**Live Market Dashboard**

A browser-based interface served by `src/mm/web.py`, with frontend assets in `web/`. It displays simulator information and live BTCUSDT public market data.

The dashboard runs inside Docker and is accessible at:

`http://127.0.0.1:4173`

**Paper Execution Interface**

The paper controller displays market observations, proposed quotes, virtual fills, inventory, fees, and marked PnL. It uses public Binance Spot Testnet market data and does not submit exchange orders.

## 4. System Architecture & Technical Approach

The architecture separates strategy, market simulation, order matching, accounting, risk management, and exchange market-data access.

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

### Main Components

| Component | Responsibility |
|---|---|
| Kalman fair value | Estimates fair value from market observations |
| Inventory skew | Adjusts quotes according to current inventory |
| Adaptive spread | Uses uncertainty and flow intensity to adjust quote distance |
| Toxicity logic | Investigates adverse selection using fill-based signals |
| Competition logic | Evaluates quote competitiveness against rival makers |
| Risk manager | Enforces position, order-size, and exposure limits |
| Paper controller | Coordinates public market data, virtual quotes, and paper execution |
| Dashboard server | Serves browser-based market and simulator views |

The simulator uses integer price ticks and lot quantities. The matching engine uses price-time priority, while accounting tracks cash, inventory, fees, and PnL.

The paper adapter uses `Decimal` arithmetic and exchange filters for price and quantity validation.

### Docker and Application Architecture

Docker provides a reproducible Python runtime using the project's pinned dependencies.

The same Docker image supports different execution modes by overriding its default command:

- Default command: market-making simulation.
- Dashboard command: starts the browser-based web server.
- Paper controller command: starts the read-only paper execution workflow.
- Test command: executes the automated test suite.

This keeps the application components modular while allowing the evaluator to launch different workflows using the same container image.

## 5. Invariants, Concurrency & Edge Conditions

| Invariant | Enforcement |
|---|---|
| Position and order-size limits | Risk manager |
| Valid exchange tick and quantity increments | Exchange-filter validation |
| Minimum quantity and notional | Testnet preflight checks |
| No naked Spot short exposure | Testnet risk gate |
| Trading disabled in paper mode | Configuration and submission-blocking tests |
| Accurate accounting and matching | Simulator test suite |

The system also tests cancellation, partial fills, inventory limits, market conditions, and risk-gate failures.

The previously executed local test suite passed **777 tests**. This count should be reconfirmed against the final committed version.

## 6. Empirical Benchmarks & Performance Metrics

Held-out competition experiments produced the following results:

| Scenario | V5 PnL | Sharpe |
|---|---:|---:|
| Against tuned competitor | 4.84 [4.02, 5.67] | 1.85 [1.52, 2.21] |
| Against V5 competitor | 6.92 [6.03, 7.79] | 2.51 [2.14, 2.88] |
| Against tight V1 competitor | 0.50 [-0.48, 1.45] | 0.29 [-0.07, 0.67] |

The tight-competitor result does not establish positive performance statistically.

The BTCUSDT realism study processed 1,729,771 aggregate trades and compared observed order-flow characteristics with simulator assumptions.

Historical paper calibration showed losses after assumed 0.1% fees per fill. Therefore, simulation performance is not evidence of live profitability.

Previously recorded validation results included:

- 777 tests passed.
- Repository CI checks passed.
- Docker image build succeeded.
- Testnet preflight checks passed.
- Order-blocking and risk-gate checks passed.

## 7. Trade-Off Analysis & Scalability Limits

**Adaptive spreads:** Wider quotes reduce adverse-selection exposure but can lose executions to tighter competitors.

**Inventory control:** Skew reduces inventory risk but may reduce spread capture.

**Simulation:** Enables repeatable experiments but cannot fully reproduce real queue priority, latency, hidden liquidity, and market impact.

**Competition:** Undercutting can increase market share while reducing PnL.

**Paper execution:** The fill model is an approximation and does not guarantee actual exchange fills.

One issue identified during review was the use of a stale fair-value estimate in the paper controller. As market prices moved, the estimate could remain behind, causing the risk gate to reject quotes that were too far from the market. This was identified as a correction required before treating the paper controller as a reliable evaluation tool.

A provisional conversion between simulator lots and BTC was also identified as an assumption requiring calibration.

The paper execution model uses a provisional conversion of `0.00002 BTC` per simulation lot and an assumed 0.1% fee. Its fill model assumes a full fill when the top of book trades through a resting quote. It does not model queue priority, hidden liquidity, latency, partial fills, or market impact.

At higher throughput, order-book operations, market-data processing, and synchronous logging may become bottlenecks. Future improvements include optimized price-level indexes, asynchronous event processing, and batched logging.

## 8. Docker Execution and Reproducibility

The application can be built and executed directly through Docker without requiring GNU Make.

All commands are run from the repository root.

### Build Docker Image

```powershell
docker build -t mm-agent .
```

### Run Market-Making Simulation

```powershell
docker run --rm mm-agent
```

This executes the default V5 market-making evaluation using the configured scenarios.

### Launch Live Market Dashboard

```powershell
docker run --rm -p 127.0.0.1:4173:4173 mm-agent python -m mm.web --host 0.0.0.0
```

Open the dashboard in a browser:

`http://127.0.0.1:4173`

### Run V5 Paper Trading Controller

```powershell
docker run --rm mm-agent python -m mm.paper_controller --duration 60 --interval 2
```

This starts a 60-second paper execution session with a two-second market-data polling interval.

### Run Automated Tests

```powershell
docker run --rm mm-agent python -m pytest -q
```

### Stop the Application

Press `Ctrl + C` in the terminal running the Docker container.

The Docker image uses Python 3.13.9 and installs the pinned runtime dependencies from `requirements.txt`.

## 9. Execution Safety and Limitations

- The default simulation evaluates strategies using simulated market conditions.
- The dashboard uses public market-data endpoints.
- The paper controller maintains virtual orders and simulated fills only.
- No real exchange orders are submitted by the paper controller.
- No API credentials are required for the documented public market-data workflows.
- Paper execution results are demonstration metrics, not evidence of live profitability.
- The paper fill model does not fully represent real exchange execution conditions.
- Testnet preflight and order-blocking checks validate safety controls but do not establish live trading readiness.

## 10. AI Assistance Audit Log

ChatGPT (GPT-6) and Claude (Anthropic) were used for development assistance, including technical discussion, code review, debugging, test planning, and documentation.

AI assistance was used to explore implementation alternatives, identify potential edge cases, review technical decisions, and improve documentation. Implementation and validation were performed against the repository's code and tests.

The identified stale fair-value issue and provisional simulator-lot conversion are documented as outstanding engineering limitations rather than being presented as resolved features.
