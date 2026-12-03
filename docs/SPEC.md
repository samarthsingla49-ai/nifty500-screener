# Nifty 500 Stock Screener — Project Specification

This document defines the architecture, data conventions, scoring rules, and database contract for the Nifty 500 Stock Screener so that all parts stay aligned.

---

## Roadmap

1. **Part 1 — Fundamental Engine ("What to Buy")** *(Current)*
   - Load Nifty 500 constituents from NSE (`ind_nifty500list.csv`) with a local CSV fallback cache.
   - Fetch fundamental financial metrics via `yfinance` (`.NS` suffix) with rate-limit safety and graceful NaN/error handling.
   - Compute a sector-aware **0–100 Fundamental Score** with per-pillar pass/fail flags.
   - Persist stocks, metrics, and scores in SQLite (`backend/data/screener.db`).
2. **Part 2 — Technical / SMA Crossover Engine ("When to Buy")** *(Current)*
   - Multi-timeframe OHLCV warm-up (`5m`/`15m`: `60d`, `1h`: `1y`, `1d`: `2y`) into `deque(maxlen=300)` buffers.
   - Fresh SMA crossover detection (`5/20` and `50/200`) on candle close with configurable volume confirmation (`>= 1.5x` 20-bar mean volume).
   - `HIGH_CONFLUENCE` tagging when `fundamental_score >= 70` and higher timeframe (`1d` or `1h`) is in an uptrend.
   - Market Replay Simulator persisting signals to `signals` table in `screener.db`.
3. **Part 3 — FastAPI Backend, WebSocket & Pluggable FeedManager** *(Current)*
   - Pluggable `FeedManager` supporting `REPLAY` (default), `POLLING` (chunked 5m `yfinance`), and `LIVE` (Upstox V3 `MarketDataStreamerV3`) with automatic graceful fallback when `UPSTOX_ACCESS_TOKEN` is missing.
   - REST endpoints (`/api/health`, `/api/fundamentals`, `/api/fundamentals/{symbol}`, `/api/signals`, `POST /api/mode`) and `WS /ws/live` with CORS for `http://localhost:5173`.
4. **Part 4 — React Frontend UI** *(Planned)*
   - Interactive dashboard consuming the REST and WebSocket endpoints.

---

## Metric Units Convention

All stored metrics in `fundamental_metrics` follow a consistent unit convention:
- **Percentages** (stored as percentage points, e.g., `18.5` = `18.5%`):
  - `roe`
  - `roce`
  - `operating_margin`
  - `net_margin`
  - `revenue_growth`
  - `eps_growth`
  - `promoter_holding`
  - `institutional_holding`
- **Multiples / Ratios** (stored as raw ratios, e.g., `0.45` = `0.45x`):
  - `debt_to_equity` (normalized from `yfinance`'s percentage representation when needed, e.g. `45.0` -> `0.45`)
  - `interest_coverage` (`EBIT / abs(Interest Expense)`)
  - `pe_ratio`
  - `peg_ratio`
- **Currency (INR)** (raw value from `yfinance`):
  - `free_cash_flow`
  - `market_cap`
- **Flags / Derived**:
  - `margin_consistency` (`0.0` to `1.0` ratio of historical periods with positive & stable margins, or `None`)

---

## Fundamental Scoring Rules (0–100)

### Standard Stocks (25 points per pillar)
1. **Profitability (25 pts)**
   - ROE > 15% (10 pts)
   - ROCE > 15–20% (10 pts)
   - Consistent Operating & Net Margins (5 pts)
   - *Pass flag (`profitability_pass`)*: `profitability_score >= 15.0` (60% of pillar max)
2. **Growth (25 pts)**
   - Revenue growth > 10–15% (12.5 pts)
   - Positive EPS growth (12.5 pts)
   - *Pass flag (`growth_pass`)*: `growth_score >= 15.0`
3. **Balance Sheet & Cash Flow (25 pts)**
   - Debt-to-Equity < 1.0 (10 pts)
   - Interest Coverage > 3x (7.5 pts)
   - Positive Free Cash Flow (7.5 pts)
   - *Pass flag (`balance_sheet_pass`)*: `balance_sheet_score >= 15.0`
4. **Valuation & Ownership (25 pts)**
   - Reasonable P/E (e.g. `0 < PE <= 30`, scaled up to `45`) (8 pts)
   - Reasonable PEG (e.g. `0 < PEG <= 1.5`, scaled up to `2.5`) (7 pts)
   - Strong Promoter & Institutional backing (10 pts)
   - *Pass flag (`valuation_pass`)*: `valuation_score >= 15.0`

### Financial Services / Banking Sector Exception
Stocks identified as Financial Services / Banking (via NSE `industry` or `yfinance` sector/industry matching `Financial`, `Bank`, `NBFC`, `Insurance`, `Capital Markets`) are **not** penalized for high Debt-to-Equity or low/missing Interest Coverage:
- **Debt-to-Equity** and **Interest Coverage** (17.5 pts) are exempted from penalty and redistributed:
  - **Profitability**: ROE weight increased (+6.0 pts -> total Profitability 31.0 pts)
  - **Growth**: EPS / Profit growth weight increased (+6.0 pts -> total Growth 31.0 pts)
  - **Valuation & Ownership**: P/E & PEG weight increased (+5.5 pts -> total Valuation 30.5 pts)
  - **Balance Sheet & Cash Flow**: Positive FCF / operating cash check retained (7.5 pts; `balance_sheet_pass` passes when FCF >= 0 or not penalized for leverage).
- Total maximum score remains **100.0**.

---

## SQLite Database Schema (`backend/data/screener.db`)

- **`stocks`**: `symbol` (PK), `company_name`, `industry`, `isin`, `yf_sector`, `yf_industry`, `is_financial_sector`, `updated_at`
- **`fundamental_metrics`**: `symbol` (PK/FK), `roe`, `roce`, `operating_margin`, `net_margin`, `margin_consistency`, `revenue_growth`, `eps_growth`, `debt_to_equity`, `interest_coverage`, `free_cash_flow`, `pe_ratio`, `peg_ratio`, `promoter_holding`, `institutional_holding`, `market_cap`, `fetch_status`, `error_message`, `fetched_at`
- **`fundamental_scores`**: `symbol` (PK/FK), `total_score`, `profitability_score`, `growth_score`, `balance_sheet_score`, `valuation_score`, `profitability_pass`, `growth_pass`, `balance_sheet_pass`, `valuation_pass`, `is_financial_sector`, `missing_metrics_count`, `scored_at`
- **`signals`**: `id` (PK), `symbol`, `timeframe`, `signal_type`, `trigger_price`, `volume_ratio`, `volume_confirmed`, `fundamental_score`, `confluence_tag`, `timestamp`, `mode` (`REPLAY` or `LIVE`), `created_at`

---

## CLI Usage

```bash
# Part 1: Fetch & score top 10 Nifty 500 stocks
python -m backend.fundamentals.cli --limit 10 --top 10

# Part 1: Run all 500 stocks
python -m backend.fundamentals.cli --top 25

# Part 2: Run Market Replay Simulator on 10 stocks from screener.db
python -m backend.market_data.replay --limit 10 --speed 50 --replay-bars 120
```
