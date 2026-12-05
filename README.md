## Architecture and Execution Guide

### 1. System Architecture

The project follows a modular architecture that separates market simulation, strategy development, market-data processing, risk management, execution, and performance evaluation.

```text
                 MARKET DATA
                      |
             +--------+--------+
             |                 |
       Simulated Market   Live Market Data
             |          (Binance Public API)
             |                 |
             v                 v
        MARKET STATE BUILDER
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
          (Bid / Ask / Skew)
                 |
                 v
          RISK MANAGEMENT
       (Limits / Invariants)
                 |
                 v
         EXECUTION ENGINE
                 |
          +------+------+
          |             |
     Simulation     Paper Trading
          |             |
          +------+------+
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

### 2. Repository Structure

```text
Yubi/
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── requirements.txt
├── requirements-dev.txt
├── compose.yaml
├── config/
│   └── default.toml
├── src/
│   └── mm/
│       ├── agent/              # Market-making strategies
│       ├── engine/             # Order book, orders, account and units
│       ├── market/             # Market events, takers and value models
│       ├── risk/               # Risk gates and monitoring
│       ├── eval/               # Evaluation, metrics, reports and plots
│       ├── paper_controller.py
│       ├── paper_engine.py
│       ├── paper_trader.py
│       ├── live_market.py
│       ├── live_quotes.py
│       ├── binance_testnet.py
│       ├── testnet_config.py
│       └── web.py
├── tests/
├── scripts/
├── web/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── docs/
└── data/
```

### 3. Main Components

| Component | Responsibility |
|---|---|
| `src/mm/agent/` | Market-making strategies and agent implementations |
| `src/mm/engine/` | Order book, order lifecycle, account state and units |
| `src/mm/market/` | Market events, taker arrivals and value models |
| `src/mm/risk/` | Risk limits, quote validation and safety monitoring |
| `src/mm/eval/` | Evaluation runner, metrics, comparisons, reports and plots |
| `config/` | Strategy parameters and market scenarios |
| `tests/` | Unit, integration and invariant tests |
| `scripts/` | Market-data collection, analysis and calibration |
| `web/` | Browser-based market dashboard |
| `docs/` | Engineering decisions, architecture documentation and benchmark results |
| `data/` | Market-data recordings and calibration datasets |
| `Dockerfile` | Reproducible application environment |
| `requirements.txt` | Pinned runtime dependencies |
| `requirements-dev.txt` | Pinned development dependencies |

### 4. Execution Modes

**Simulation Mode**

The configured market-making agent interacts with the simulated order book. The evaluation engine measures PnL, spread capture, inventory exposure and robustness across different market scenarios and random seeds.

**Live Market Dashboard Mode**

The dashboard server provides simulator information and live BTCUSDT market-data views using public Binance market-data endpoints.

**Paper Trading Mode**

The V5 (`final`) strategy consumes public Binance Spot Testnet market data and maintains virtual quotes, fills, inventory and marked PnL. It does not submit, cancel or modify exchange orders.

### 5. One-Command Execution

The project provides a single-command Docker workflow to build the application and execute a sample evaluation.

Run the following command from the repository root in PowerShell:

```powershell
New-Item -ItemType Directory -Force results | Out-Null; docker build -t mm-agent .; if ($LASTEXITCODE -eq 0) { docker run --rm --mount "type=bind,source=$($PWD.Path)\results,target=/app/results" mm-agent python -m mm --seeds dev --scenarios base --steps 50 --workers 4 --out /app/results }
```

This command:

1. Creates the results directory.
2. Builds the Docker image.
3. Runs the V5 (`final`) market-making agent.
4. Evaluates the base scenario using the development seed set.
5. Uses four parallel workers and 50 simulation steps per episode.
6. Saves evaluation outputs to the local `results/` directory.

**Generated output:**

- `results/episodes.csv` — episode-level evaluation results.
- `results/report.md` — evaluation summary and metrics.
- `results/plots/` — generated performance plots.

This is a quick sample evaluation for demonstrating reproducible execution. It does not replace the full held-out evaluation or adversarial stress tests.

### 6. Docker Setup and Additional Commands

Docker provides a consistent Python runtime and avoids requiring a local virtual environment to run the application.

Run all commands from the repository root.

#### Step 1: Build the Docker image

```powershell
docker build -t mm-agent .
```

#### Step 2: Run the default market-making evaluation

```powershell
docker run --rm mm-agent
```

This executes the default V5 market-making evaluation using the configured scenarios and held-out seeds.

#### Step 3: Start the live market dashboard

```powershell
docker run --rm -p 127.0.0.1:4173:4173 mm-agent python -m mm.web --host 0.0.0.0
```

Open the dashboard in your browser:

**http://127.0.0.1:4173**

The dashboard runs inside Docker and is accessible through the mapped local port.

#### Step 4: Run the V5 paper trading controller

```powershell
docker run --rm mm-agent python -m mm.paper_controller --duration 60 --interval 2
```

This starts a 60-second paper execution session with a two-second market-data polling interval.

#### Step 5: Run automated tests

```powershell
docker run --rm mm-agent python -m pytest -q
```

#### Step 6: Stop the running application

Press `Ctrl + C` in the terminal running the Docker container.

### 7. Local Python Execution (Optional)

Python can also be used directly for development and debugging.

Set the source directory:

```powershell
$env:PYTHONPATH = "src"
```

Run the paper controller:

```powershell
python -m mm.paper_controller --duration 60 --interval 2
```

Run tests:

```powershell
python -m pytest -q
```

### 8. Execution Safety and Limitations

- The default simulation evaluates strategies using simulated market conditions.
- The dashboard uses public market-data endpoints.
- The paper controller maintains virtual orders and simulated fills only.
- No real exchange orders are submitted by the paper controller.
- No API credentials are required for the documented public market-data workflows.
- Paper execution uses explicit assumptions for fees, lot conversion and fills. Its results are demonstration metrics, not evidence of live profitability.
- Queue priority, hidden liquidity, latency, partial fills and market impact are not fully modeled by the paper fill engine.

### 9. Development and Evaluation

The repository also contains scripts for:

- Strategy calibration and parameter tuning.
- Historical BTCUSDT market-data collection.
- Order-book and trade-flow analysis.
- Stress testing across market scenarios.
- Benchmarking and deterministic evaluation.
- Testnet preflight and risk-gate validation.

These utilities are available under the `scripts/` directory. Engineering decisions and evaluation results are documented under `docs/`.
