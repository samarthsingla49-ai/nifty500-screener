# NIFTY.500 — Live Fundamental & Multi-Timeframe Stock Screener

**What to Buy + When to Buy — automated across all 500 Nifty stocks with zero chart clutter.**  
A full-stack quantitative screener combining 0–100 sector-aware fundamental health scoring with real-time `5m`, `15m`, `1h`, and `1d` SMA crossover detection over Upstox API V3, `yfinance`, or an instant built-in Replay Simulator.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=flat-square&logo=sqlite&logoColor=white)
![Upstox API V3](https://img.shields.io/badge/Upstox_API-V3-6366F1?style=flat-square)

---

## Demo

> **30-Second Product Walkthrough** (`1080p`, rendered with Remotion in [`demo-video/out/nifty500-demo.mp4`](demo-video/out/nifty500-demo.mp4))

 https://github.com/user-attachments/assets/11107638-5e56-4865-b64b-5dd982d0b956

| Live Signals ("When to Buy") | 4-Pillar Fundamental Drawer ("What to Buy") |
| :---: | :---: |
| ![Live Signals Dashboard](docs/assets/live-signals.png) | ![HDFCBANK 4-Pillar Drawer](docs/assets/fundamental-drawer.png) |

---

## Key Features

- **Fundamental Engine ("What to Buy")**
  - Loads all 501 NSE Nifty 500 constituents (with offline CSV fallback) and scores each stock **0–100** across 4 pillars: **Profitability** (ROE, ROCE, Margins), **Growth** (Revenue CAGR, EPS Growth), **Balance Sheet & FCF** (Debt-to-Equity, Interest Coverage, Free Cash Flow), and **Valuation & Ownership** (P/E, PEG, Promoter & Institutional holdings).
  - **Sector-Aware Banking / NBFC Scoring**: Automatically exempts Financial Services & Banking stocks (`HDFCBANK`, `ICICIBANK`, `AUBANK`, etc.) from Debt-to-Equity and Interest Coverage penalties, redistributing weights to ROE, profit growth, and valuation.
- **Technical Signal Engine ("When to Buy")**
  - Maintains rolling `300`-candle buffers across **`5m`**, **`15m`**, **`1h`**, and **`1d`** timeframes.
  - Fires transition-only alerts on candle close for **`5/20` Bullish/Bearish** and **`50/200` Golden/Death Cross** crossovers, confirmed by **`1.5x+` 20-period average volume spikes** (configurable `1.2x`–`3.0x`).
- **High-Confluence Filter**
  - Tags fresh bullish breakouts as `HIGH_CONFLUENCE` when **Fundamental Score ≥ 70** and the higher timeframe (`1d` or `1h`) is in an uptrend.
- **3 Pluggable Feed Modes**
  - **`REPLAY`** *(Default — zero API keys needed)*: Streams historical `5m` candles chronologically at `10x–50x` speed.
  - **`POLLING`** *(Zero API keys needed)*: Batched 5-minute `yfinance` poller in rate-limit-safe chunks.
  - **`LIVE`** *(Upstox API V3)*: Real-time `MarketDataStreamerV3` (`full` mode) with `<= 28`-day chunked historical warm-up and automatic graceful fallback if `UPSTOX_ACCESS_TOKEN` is unset.

---

## Architecture

```mermaid
flowchart LR
    subgraph Feeds["Pluggable FeedManager"]
        U["Upstox API V3<br/>(LIVE WebSocket)"]
        Y["yfinance Poller<br/>(POLLING 5m)"]
        R["Replay Simulator<br/>(REPLAY 10x–50x)"]
    end

    Feeds --> BUF["Multi-Timeframe Buffer<br/>(5m → 15m / 1h / 1d)"]
    BUF --> ENG["SMA Crossover &<br/>Volume Engine"]
    DB[("SQLite<br/>screener.db")] <--> ENG
    DB <--> API["FastAPI Server<br/>REST + WS /ws/live"]
    ENG -->|Live Signal Broadcast| API
    API <--> UI["React + Tailwind v4<br/>Obsidian Terminal UI"]
```

---

## Quick Start (Zero-Key Reviewer Setup)

Run the entire stack immediately in **`REPLAY`** mode with **no API keys required**:

### 1. Clone & Install Backend
```bash
git clone https://github.com/<your-username>/nifty500-screener.git
cd nifty500-screener
pip install -r requirements.txt
cp .env.example .env
```

### 2. Populate Sample Fundamentals (or All 500 Stocks)
```bash
# Quick setup (~30 seconds for 15 stocks)
python -m backend.fundamentals.cli --limit 15 --top 15

# Full Nifty 500 universe (~12 minutes with rate-limit safety)
python -m backend.fundamentals.cli --delay 0.15 --top 25
```

### 3. Start Backend & Frontend
```bash
# Terminal 1 — FastAPI + WebSocket server
python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — React + Vite dashboard
cd frontend
npm install
npm run dev -- --port 5173
```
Open **http://localhost:5173** in your browser.

### Optional: Enable `LIVE` Mode (Upstox API V3)
Edit `.env` and add your Upstox V3 access token:
```env
FEED_MODE=LIVE
UPSTOX_ACCESS_TOKEN=your_upstox_token_here
```
Verify connectivity before starting the server:
```bash
python -m backend.scripts.verify_upstox
```

---

## API Reference

| Method & Endpoint | Description |
|---|---|
| `GET /api/health` | Returns active feed mode (`REPLAY` / `POLLING` / `LIVE`), tracked stock count, `upstox_configured`, and live status message. |
| `GET /api/fundamentals` | Lists Nifty 500 stocks with `sector`, `min_score`, `search`, `sort_by`, and `limit` filters. |
| `GET /api/fundamentals/{symbol}` | Full 4-pillar score breakdown, pass/fail flags, and financial ratios for one stock. |
| `GET /api/signals` | Lists triggered SMA crossovers filtered by `timeframe`, `signal_type`, `min_fundamental_score`, `volume_confirmed`, and `confluence_only`. |
| `POST /api/mode` | Switches active feed mode (`REPLAY`, `POLLING`, `LIVE`) and updates `volume_threshold` / `replay_speed` / `stock_limit`. |
| `WS /ws/live` | Real-time WebSocket stream broadcasting newly triggered crossover signals and heartbeats. |

---

## Testing

Run the full unit & integration test suite (Fundamentals, Signals, FeedManager, and FastAPI/WebSocket):

```bash
python -m pytest backend/tests/ -v
```
