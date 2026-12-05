const scenarios = {
  base: { title: "Base", badge: "TRAINING", sharpe: 4.61, pnl: 14.37, drawdown: 1.86, inventory: 4.42, tuned: 3.23, gain: 43 },
  toxic: { title: "Toxic", badge: "TRAINING", sharpe: 5.19, pnl: 17.17, drawdown: 1.82, inventory: 4.26, tuned: 4.01, gain: 29 },
  uniform: { title: "Uniform takers", badge: "UNSEEN", sharpe: 2.46, pnl: 6.83, drawdown: 2.13, inventory: 4.35, tuned: 2.08, gain: 18 },
  heavy_takers: { title: "Heavy-tail takers", badge: "UNSEEN", sharpe: 4.41, pnl: 14.03, drawdown: 1.88, inventory: 4.47, tuned: 2.86, gain: 54 },
  bursty: { title: "Bursty takers", badge: "UNSEEN", sharpe: 4.37, pnl: 13.81, drawdown: 2.16, inventory: 4.45, tuned: 2.96, gain: 48 },
  heavy_sizes: { title: "Heavy-tail sizes", badge: "UNSEEN", sharpe: 3.48, pnl: 10.91, drawdown: 2.16, inventory: 4.46, tuned: 2.38, gain: 46 },
  fat_tail: { title: "Fat-tail value", badge: "UNSEEN", sharpe: 4.72, pnl: 14.68, drawdown: 1.73, inventory: 4.28, tuned: 3.39, gain: 39 },
  realistic: { title: "Realistic mix", badge: "UNSEEN", sharpe: 3.01, pnl: 9.30, drawdown: 2.23, inventory: 4.43, tuned: 2.19, gain: 37 },
  vs_v1: { title: "vs V1 maker", badge: "COMPETITION", sharpe: 0.29, pnl: 0.50, drawdown: 2.86, inventory: 5.20, tuned: 0.08, gain: 263 },
  vs_tuned: { title: "vs tuned maker", badge: "COMPETITION", sharpe: 1.85, pnl: 4.84, drawdown: 2.18, inventory: 5.10, tuned: 1.29, gain: 43 },
  vs_final: { title: "vs V5 maker", badge: "COMPETITION", sharpe: 2.51, pnl: 6.92, drawdown: 2.14, inventory: 4.80, tuned: 1.93, gain: 30 }
};

const sharpeData = {
  base: [0.18, 1.10, 3.23, 4.61],
  toxic: [0.41, 2.80, 4.01, 5.19],
  uniform: [0.70, 1.27, 2.08, 2.46],
  heavy_takers: [0.04, 0.82, 2.86, 4.41],
  bursty: [0.09, 0.91, 2.96, 4.37],
  heavy_sizes: [-0.50, 0.26, 2.38, 3.48],
  fat_tail: [0.47, 1.29, 3.39, 4.72],
  realistic: [-0.54, 0.17, 2.19, 3.01],
  vs_v1: [-1.17, -1.17, 0.08, 0.29],
  vs_tuned: [0.51, 0.64, 1.29, 1.85],
  vs_final: [0.44, 0.77, 1.93, 2.51]
};

const labels = ["V1", "V2", "TUNED", "V5"];
const chart = document.querySelector("#sharpeChart");

function renderChart(key) {
  const values = sharpeData[key];
  const max = Math.max(...values, 5);
  const min = Math.min(...values, 0);
  chart.innerHTML = "";

  labels.forEach((label, index) => {
    const group = document.createElement("div");
    group.className = "bar-group";
    group.dataset.label = label;
    const v1 = document.createElement("div");
    v1.className = "bar v1";
    v1.style.height = `${Math.max(4, ((values[index] - min) / (max - min)) * 86)}%`;
    v1.innerHTML = `<span>${values[index].toFixed(2)}</span>`;
    const v5 = document.createElement("div");
    v5.className = "bar v5";
    v5.style.height = `${index === 3 ? 86 : 0}%`;
    v5.style.opacity = index === 3 ? "1" : "0";
    v5.innerHTML = `<span>${values[index].toFixed(2)}</span>`;
    if (index === 3) v1.style.height = "86%";
    group.append(v1, v5);
    chart.append(group);
  });
}

function setScenario(key) {
  const data = scenarios[key];
  document.querySelector("#scenarioTitle").textContent = data.title;
  document.querySelector("#scenarioBadge").textContent = data.badge;
  document.querySelector("#statSharpe").textContent = data.sharpe.toFixed(2);
  document.querySelector("#statPnl").textContent = data.pnl.toFixed(2);
  document.querySelector("#statDrawdown").textContent = data.drawdown.toFixed(2);
  document.querySelector("#statInventory").textContent = data.inventory.toFixed(2);
  document.querySelector("#gainValue").textContent = data.gain >= 0 ? `+${data.gain}%` : `${data.gain}%`;
  document.querySelector("#gainTrack").style.width = `${Math.min(92, data.gain)}%`;
  renderChart(key);
}

document.querySelector("#scenarioSelect").addEventListener("change", (event) => setScenario(event.target.value));

let selectedMethod = "V5";
let episode = null;
let playbackIndex = 0;
let playbackTimer = null;
let simulationRunning = false;
let tickSize = 0.01;

document.querySelectorAll(".method-option").forEach((button) => {
  button.addEventListener("click", () => {
    if (simulationRunning) stopPlayback(`Run ${button.dataset.method} simulation`);
    document.querySelectorAll(".method-option").forEach((option) => {
      option.classList.remove("active");
      option.setAttribute("aria-pressed", "false");
    });
    button.classList.add("active");
    button.setAttribute("aria-pressed", "true");

    const method = button.dataset.method;
    selectedMethod = method;
    document.querySelectorAll(".timeline article").forEach((card) => card.classList.remove("selected"));
    const timelineIndex = method === "V1" ? 1 : method === "V2" ? 2 : 3;
    document.querySelectorAll(".timeline article")[timelineIndex].classList.add("selected");

    document.querySelector("#simulationStatus").textContent =
      `${method} selected. Run the simulation to calculate its actual quotes.`;
    document.querySelector("#runSimulation").setAttribute("aria-label", `Run ${method} simulation`);
  });
});

function renderBook(record) {
  const asks = document.querySelector("#asks");
  const bids = document.querySelector("#bids");
  const bid = record.bid_price;
  const ask = record.ask_price;
  const formatPrice = (price) => price === null ? "—" : `$${price.toFixed(2)}`;
  asks.innerHTML = ask === null
    ? `<div class="book-row ask"><span>No ask quote</span><span>—</span><span></span></div>`
    : `<div class="book-row ask" style="--depth:${Math.min(100, record.ask_size * 8)}%"><span>${record.ask_size} lots</span><span>${ask.toFixed(2)}</span><span>ASK</span></div>`;
  bids.innerHTML = bid === null
    ? `<div class="book-row bid"><span>No bid quote</span><span>—</span><span></span></div>`
    : `<div class="book-row bid" style="--depth:${Math.min(100, record.bid_size * 8)}%"><span>${record.bid_size} lots</span><span>${bid.toFixed(2)}</span><span>BID</span></div>`;

  const spread = bid === null || ask === null ? null : Number((ask - bid).toFixed(8));
  const spreadLabel = spread === null
    ? "—"
    : `$${spread.toFixed(2)} · ${Math.round(spread / tickSize)} ticks`;
  document.querySelector("#spreadValue").textContent = spreadLabel;
  document.querySelector("#exampleBid").textContent = formatPrice(bid);
  document.querySelector("#exampleAsk").textContent = formatPrice(ask);
  document.querySelector("#exampleSpread").textContent = spreadLabel;
  document.querySelector("#exampleInventory").textContent =
    `${record.position > 0 ? "+" : ""}${record.position} lots`;
  document.querySelector("#midPrice").textContent = formatPrice(record.fair_value);
  document.querySelector("#priceDelta").textContent = `STEP ${record.step}`;
  document.querySelector("#stepValue").textContent = `${record.step} / ${episode.steps.length - 1}`;
  document.querySelector("#positionValue").textContent =
    `${record.position > 0 ? "+" : ""}${record.position} lots`;
}

function showStep(index) {
  playbackIndex = index;
  renderBook(episode.steps[index]);
}

async function loadEpisode(method) {
  document.querySelector("#simulationStatus").textContent = `Calculating ${method} episode…`;
  const response = await fetch(`/api/episode?method=${encodeURIComponent(method)}`, { cache: "no-store" });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || `Simulator request failed (${response.status})`);
  }
  episode = await response.json();
  tickSize = episode.tick_size;
  showStep(0);
  document.querySelector("#simulationStatus").textContent =
    `${episode.method} · deterministic seed ${episode.seed} · computed by the simulator.`;
}

function stopPlayback(label) {
  clearInterval(playbackTimer);
  playbackTimer = null;
  simulationRunning = false;
  document.querySelector("#runSimulation").innerHTML = `<span class="status-dot"></span> ${label}`;
}

document.querySelector("#runSimulation").addEventListener("click", async () => {
  const button = document.querySelector("#runSimulation");
  if (simulationRunning) {
    stopPlayback("Resume simulation");
    return;
  }

  button.disabled = true;
  try {
    if (!episode || episode.method !== selectedMethod) {
      await loadEpisode(selectedMethod);
    }
    if (playbackIndex >= episode.steps.length - 1) showStep(0);
    simulationRunning = true;
    button.innerHTML = `<span class="status-dot"></span> Pause simulation`;
    button.disabled = false;
    playbackTimer = setInterval(() => {
      if (playbackIndex >= episode.steps.length - 1) {
        stopPlayback("Run again");
        document.querySelector("#simulationStatus").textContent =
          `${episode.method} episode complete · seed ${episode.seed}.`;
        return;
      }
      showStep(playbackIndex + 1);
    }, 40);
  } catch (error) {
    document.querySelector("#simulationStatus").textContent = `Simulation error: ${error.message}`;
    stopPlayback("Run simulation");
    button.disabled = false;
  }
});

loadEpisode(selectedMethod).catch((error) => {
  document.querySelector("#simulationStatus").textContent = `Could not load simulator: ${error.message}`;
});

function formatExchangePrice(value) {
  return `$${Number(value).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 8
  })}`;
}

async function loadMarketSnapshot() {
  const status = document.querySelector("#marketStatus");
  const light = document.querySelector("#marketStatusLight");
  try {
    const response = await fetch("/api/market", { cache: "no-store" });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || `Market feed failed (${response.status})`);

    const bid = formatExchangePrice(payload.bid_price);
    const ask = formatExchangePrice(payload.ask_price);
    const spread = formatExchangePrice(payload.spread);
    document.querySelector("#liveBidPrice").textContent = bid;
    document.querySelector("#liveBidSize").textContent = `${payload.bid_size} BTC available`;
    document.querySelector("#liveAskPrice").textContent = ask;
    document.querySelector("#liveAskSize").textContent = `${payload.ask_size} BTC available`;
    document.querySelector("#liveMidPrice").textContent = formatExchangePrice(payload.mid_price);
    document.querySelector("#spreadAskOperand").textContent = ask;
    document.querySelector("#spreadBidOperand").textContent = bid;
    document.querySelector("#liveSpread").textContent = spread;
    document.querySelector("#spreadExplanation").textContent =
      `${ask} − ${bid} = ${spread} USDT per BTC`;
    document.querySelector("#marketUpdated").textContent =
      `Received ${new Date(payload.received_at).toLocaleTimeString()}`;
    status.textContent = `${payload.venue} · ${payload.symbol} · LIVE`;
    light.classList.add("connected");
    light.classList.remove("error");
  } catch (error) {
    status.textContent = `Feed unavailable: ${error.message}`;
    light.classList.remove("connected");
    light.classList.add("error");
    document.querySelector("#marketUpdated").textContent = "Retrying in 5 seconds";
    [
      "#liveBidPrice", "#liveBidSize", "#liveAskPrice", "#liveAskSize",
      "#liveMidPrice", "#spreadAskOperand", "#spreadBidOperand", "#liveSpread"
    ].forEach((selector) => {
      document.querySelector(selector).textContent = "—";
    });
    document.querySelector("#spreadExplanation").textContent =
      "Spread calculation unavailable until valid exchange data arrives.";
  }
}

loadMarketSnapshot();
window.setInterval(loadMarketSnapshot, 5000);

const chartElement = document.querySelector("#liveCandleChart");
const chartIntervalSelect = document.querySelector("#chartInterval");
let selectedChartInterval = chartIntervalSelect.value;
let chartTimer = null;
let chartRequestId = 0;
let liveCandles = [];

function createSvgElement(tag, attributes = {}, text) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attributes).forEach(([name, value]) => {
    element.setAttribute(name, String(value));
  });
  if (text !== undefined) element.textContent = text;
  return element;
}

function renderLiveCandles(candles) {
  const width = 1100;
  const height = 520;
  const plot = { left: 24, right: 92, top: 24, priceBottom: 340, volumeTop: 382, volumeBottom: 478 };
  const plotWidth = width - plot.left - plot.right;
  const priceHeight = plot.priceBottom - plot.top;
  const priceValues = candles.flatMap((candle) => [candle.high, candle.low]);
  const rawMin = Math.min(...priceValues);
  const rawMax = Math.max(...priceValues);
  const padding = Math.max((rawMax - rawMin) * 0.06, rawMax * 0.00015);
  const minPrice = rawMin - padding;
  const maxPrice = rawMax + padding;
  const priceY = (price) => plot.top + (maxPrice - price) * priceHeight / (maxPrice - minPrice);
  const candleStep = plotWidth / candles.length;
  const candleWidth = Math.max(2, Math.min(9, candleStep * 0.62));
  const maxVolume = Math.max(...candles.map((candle) => candle.volume), 0.00000001);
  const volumeHeight = plot.volumeBottom - plot.volumeTop;
  const latest = candles[candles.length - 1];
  const elements = [];
  const overlays = [];

  for (let index = 0; index <= 5; index += 1) {
    const fraction = index / 5;
    const y = plot.top + fraction * priceHeight;
    const value = maxPrice - fraction * (maxPrice - minPrice);
    elements.push(
      createSvgElement("line", {
        class: "chart-grid",
        x1: plot.left,
        x2: width - plot.right,
        y1: y,
        y2: y
      }),
      createSvgElement("text", {
        class: "chart-axis",
        x: width - plot.right + 10,
        y: y + 4
      }, formatExchangePrice(value))
    );
  }

  elements.push(createSvgElement("line", {
    class: "chart-grid",
    x1: plot.left,
    x2: width - plot.right,
    y1: plot.volumeTop,
    y2: plot.volumeTop
  }));
  elements.push(createSvgElement("text", {
    class: "chart-axis",
    x: plot.left,
    y: plot.volumeTop - 8
  }, "VOLUME"));

  const movingAverage = (period) => candles.map((candle, index) => {
    if (index < period - 1) return null;
    const window = candles.slice(index - period + 1, index + 1);
    return {
      index,
      value: window.reduce((sum, item) => sum + item.close, 0) / period
    };
  }).filter((point) => point !== null);

  [
    { period: 99, className: "ma99" },
    { period: 25, className: "ma25" },
    { period: 7, className: "ma7" }
  ].forEach(({ period, className }) => {
    const points = movingAverage(period);
    if (points.length < 2) return;
    const path = points.map((point, index) => {
      const x = plot.left + (point.index + 0.5) * candleStep;
      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)},${priceY(point.value).toFixed(2)}`;
    }).join(" ");
    overlays.push(createSvgElement("path", {
      class: `chart-ma-line ${className}`,
      d: path
    }));
  });

  candles.forEach((candle, index) => {
    const center = plot.left + (index + 0.5) * candleStep;
    const rising = candle.close >= candle.open;
    const candleClass = rising ? "chart-candle-up" : "chart-candle-down";
    const openY = priceY(candle.open);
    const closeY = priceY(candle.close);
    const bodyTop = Math.min(openY, closeY);
    const bodyHeight = Math.max(1, Math.abs(closeY - openY));
    const barHeight = candle.volume / maxVolume * volumeHeight;
    elements.push(
      createSvgElement("line", {
        class: `chart-wick ${candleClass}`,
        x1: center,
        x2: center,
        y1: priceY(candle.high),
        y2: priceY(candle.low)
      }),
      createSvgElement("rect", {
        class: candleClass,
        x: center - candleWidth / 2,
        y: bodyTop,
        width: candleWidth,
        height: bodyHeight
      }),
      createSvgElement("rect", {
        class: `chart-volume ${candleClass}`,
        x: center - candleWidth / 2,
        y: plot.volumeBottom - barHeight,
        width: candleWidth,
        height: Math.max(1, barHeight)
      })
    );
  });

  elements.push(...overlays);
  const currentY = priceY(latest.close);
  const currentLabel = formatExchangePrice(latest.close);
  elements.push(
    createSvgElement("line", {
      class: "chart-current-line",
      x1: plot.left,
      x2: width - plot.right,
      y1: currentY,
      y2: currentY
    }),
    createSvgElement("rect", {
      class: "chart-current-tag",
      x: width - plot.right + 4,
      y: currentY - 10,
      width: plot.right - 8,
      height: 20,
      rx: 2
    }),
    createSvgElement("text", {
      class: "chart-current-label",
      x: width - plot.right + 8,
      y: currentY + 4
    }, currentLabel)
  );

  const timeIndexes = [...new Set([0, Math.floor((candles.length - 1) / 2), candles.length - 1])];
  timeIndexes.forEach((index, labelIndex) => {
    const candle = candles[index];
    const labelDate = new Date(candle.openTime);
    const label = selectedChartInterval === "1d"
      ? labelDate.toLocaleDateString([], { month: "short", day: "numeric" })
      : labelDate.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const x = plot.left + (index + 0.5) * candleStep;
    elements.push(createSvgElement("text", {
      class: "chart-axis",
      x,
      y: height - 14,
      "text-anchor": labelIndex === 0 ? "start" : labelIndex === timeIndexes.length - 1 ? "end" : "middle"
    }, label));
  });

  chartElement.replaceChildren(...elements);
  chartElement.setAttribute(
    "aria-label",
    `Binance BTCUSDT ${selectedChartInterval} candlestick chart with ${candles.length} live candles`
  );
  document.querySelector("#chartOpen").textContent = formatExchangePrice(latest.open);
  document.querySelector("#chartHigh").textContent = formatExchangePrice(latest.high);
  document.querySelector("#chartLow").textContent = formatExchangePrice(latest.low);
  document.querySelector("#chartClose").textContent = currentLabel;
  document.querySelector("#chartVolume").textContent =
    `${latest.volume.toLocaleString("en-US", { maximumFractionDigits: 3 })} BTC`;
}

async function loadLiveCandles() {
  const requestId = ++chartRequestId;
  const interval = selectedChartInterval;
  const status = document.querySelector("#chartStatus");
  const light = document.querySelector("#chartStatusLight");
  try {
    const response = await fetch(`/api/klines?interval=${encodeURIComponent(interval)}`, {
      cache: "no-store"
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || `Candle feed failed (${response.status})`);
    if (requestId !== chartRequestId) return;

    const candles = payload.candles.map((candle) => ({
      openTime: Number(candle.open_time),
      open: Number(candle.open),
      high: Number(candle.high),
      low: Number(candle.low),
      close: Number(candle.close),
      volume: Number(candle.volume)
    })).filter((candle) =>
      Number.isFinite(candle.openTime)
      && [candle.open, candle.high, candle.low, candle.close, candle.volume].every(Number.isFinite)
    );
    if (candles.length === 0) throw new Error("No valid candles were received");

    liveCandles = candles;
    renderLiveCandles(liveCandles);
    status.textContent = `${payload.venue} · ${payload.symbol} · LIVE · ${interval}`;
    document.querySelector("#chartUpdated").textContent =
      `Updated ${new Date(payload.received_at).toLocaleTimeString()}`;
    light.classList.add("connected");
    light.classList.remove("error");
  } catch (error) {
    if (requestId !== chartRequestId) return;
    status.textContent = liveCandles.length
      ? `Feed delayed · showing last ${interval} update`
      : `Feed unavailable: ${error.message}`;
    light.classList.remove("connected");
    light.classList.add("error");
    if (liveCandles.length === 0) {
      chartElement.replaceChildren(createSvgElement(
        "text",
        { class: "chart-placeholder", x: 550, y: 250, "text-anchor": "middle" },
        "Live candle data is unavailable. Retrying shortly."
      ));
    }
  } finally {
    if (requestId === chartRequestId) {
      window.clearTimeout(chartTimer);
      chartTimer = window.setTimeout(loadLiveCandles, 5000);
    }
  }
}

chartIntervalSelect.addEventListener("change", () => {
  selectedChartInterval = chartIntervalSelect.value;
  window.clearTimeout(chartTimer);
  document.querySelector("#chartStatus").textContent =
    `Loading ${selectedChartInterval} BTCUSDT candles…`;
  loadLiveCandles();
});

loadLiveCandles();

renderChart("base");
