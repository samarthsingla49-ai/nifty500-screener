"""Batch fundamental financial data fetcher using yfinance."""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

import numpy as np
import pandas as pd
import yfinance as yf

from backend.fundamentals.universe import StockConstituent

logger = logging.getLogger(__name__)


@dataclass
class FundamentalMetrics:
    """Normalized fundamental metrics for a single stock.

    Percentages (ROE, ROCE, margins, growth, holdings) are stored in percentage points
    (e.g. 18.5 for 18.5%). Ratios (D/E, Interest Coverage, P/E, PEG) are stored as multiples.
    """

    symbol: str
    yf_sector: Optional[str] = None
    yf_industry: Optional[str] = None

    # Profitability (%)
    roe: Optional[float] = None
    roce: Optional[float] = None
    operating_margin: Optional[float] = None
    net_margin: Optional[float] = None
    margin_consistency: Optional[float] = None  # 0.0 to 1.0

    # Growth (%)
    revenue_growth: Optional[float] = None
    eps_growth: Optional[float] = None

    # Balance Sheet & Cash Flow
    debt_to_equity: Optional[float] = None  # ratio, e.g. 0.45
    interest_coverage: Optional[float] = None  # multiple, e.g. 6.2
    free_cash_flow: Optional[float] = None  # currency

    # Valuation & Ownership
    pe_ratio: Optional[float] = None
    peg_ratio: Optional[float] = None
    promoter_holding: Optional[float] = None  # %
    institutional_holding: Optional[float] = None  # %
    market_cap: Optional[float] = None

    fetch_status: str = "ok"
    error_message: Optional[str] = None
    fetched_at: str = ""


def _clean_float(value: Any) -> Optional[float]:
    """Convert value to a finite float, or return None if missing/NaN/Inf."""
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _to_percent(value: Any) -> Optional[float]:
    """Convert a decimal ratio (e.g. 0.185) from yfinance into percentage points (18.5)."""
    num = _clean_float(value)
    if num is None:
        return None
    return round(num * 100.0, 4)


def _get_statement_series(df: Optional[pd.DataFrame], candidate_labels: Iterable[str]) -> Optional[pd.Series]:
    """Return the first matching row series from a yfinance financial statement DataFrame."""
    if df is None or df.empty:
        return None
    index_lookup = {str(idx).strip().lower(): idx for idx in df.index}
    for label in candidate_labels:
        key = label.strip().lower()
        if key in index_lookup:
            series = df.loc[index_lookup[key]].dropna()
            if not series.empty:
                return series
    return None


def _latest_statement_value(df: Optional[pd.DataFrame], candidate_labels: Iterable[str]) -> Optional[float]:
    """Return the most recent non-NaN value for any matching row label."""
    series = _get_statement_series(df, candidate_labels)
    if series is None or series.empty:
        return None
    # yfinance columns are typically sorted newest-first, ensure by sorting index descending if datetime
    try:
        series = series.sort_index(ascending=False)
    except Exception:
        pass
    return _clean_float(series.iloc[0])


def _compute_cagr_or_yoy_percent(series: Optional[pd.Series]) -> Optional[float]:
    """Compute CAGR (if >= 2 periods) or YoY growth % from a statement series."""
    if series is None or len(series) < 2:
        return None
    try:
        series = series.sort_index(ascending=False)
    except Exception:
        pass

    latest = _clean_float(series.iloc[0])
    oldest = _clean_float(series.iloc[-1])
    prev = _clean_float(series.iloc[1])

    periods = len(series) - 1
    if latest is not None and oldest is not None and oldest > 0 and latest > 0 and periods >= 2:
        cagr = ((latest / oldest) ** (1.0 / periods) - 1.0) * 100.0
        return round(cagr, 4)
    if latest is not None and prev is not None and prev != 0:
        yoy = ((latest - prev) / abs(prev)) * 100.0
        return round(yoy, 4)
    return None


def _compute_margin_consistency(income_stmt: Optional[pd.DataFrame]) -> Optional[float]:
    """Compute margin consistency in [0.0, 1.0] across available annual periods."""
    rev = _get_statement_series(income_stmt, ["Total Revenue", "Operating Revenue"])
    net_inc = _get_statement_series(income_stmt, ["Net Income", "Net Income Common Stockholders"])
    if rev is None or net_inc is None:
        return None

    common_cols = rev.index.intersection(net_inc.index)
    if len(common_cols) == 0:
        return None

    margins: List[float] = []
    for col in common_cols:
        r = _clean_float(rev[col])
        ni = _clean_float(net_inc[col])
        if r is not None and ni is not None and r > 0:
            margins.append((ni / r) * 100.0)

    if not margins:
        return None

    positive_ratio = sum(1 for m in margins if m > 0) / len(margins)
    if len(margins) == 1:
        return round(positive_ratio, 4)

    mean_m = float(np.mean(margins))
    std_m = float(np.std(margins))
    # Stability penalty if standard deviation is large relative to mean or > 10pp
    if mean_m <= 0:
        stability = 0.0
    else:
        cv = std_m / max(abs(mean_m), 1.0)
        stability = max(0.0, min(1.0, 1.0 - (cv / 1.5)))

    return round(0.6 * positive_ratio + 0.4 * stability, 4)


def extract_metrics_from_ticker(symbol: str, ticker: yf.Ticker) -> FundamentalMetrics:
    """Extract and normalize fundamental metrics from a yfinance Ticker object."""
    now_iso = datetime.now(timezone.utc).isoformat()
    metrics = FundamentalMetrics(symbol=symbol, fetched_at=now_iso)

    info: Dict[str, Any] = {}
    try:
        info = ticker.info or {}
    except Exception as exc:
        logger.debug("%s: failed to fetch ticker.info (%s)", symbol, exc)

    try:
        income_stmt = ticker.income_stmt
    except Exception:
        income_stmt = None

    try:
        balance_sheet = ticker.balance_sheet
    except Exception:
        balance_sheet = None

    try:
        cashflow = ticker.cashflow
    except Exception:
        cashflow = None

    metrics.yf_sector = info.get("sector")
    metrics.yf_industry = info.get("industry")
    metrics.market_cap = _clean_float(info.get("marketCap"))

    # --- Profitability ---
    metrics.roe = _to_percent(info.get("returnOnEquity"))
    if metrics.roe is None:
        net_income = _latest_statement_value(income_stmt, ["Net Income", "Net Income Common Stockholders"])
        equity = _latest_statement_value(
            balance_sheet, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
        )
        if net_income is not None and equity is not None and equity > 0:
            metrics.roe = round((net_income / equity) * 100.0, 4)

    # ROCE = EBIT / (Total Assets - Current Liabilities)
    ebit = _latest_statement_value(income_stmt, ["EBIT", "Operating Income"])
    total_assets = _latest_statement_value(balance_sheet, ["Total Assets"])
    curr_liab = _latest_statement_value(balance_sheet, ["Current Liabilities", "Total Current Liabilities"])
    if ebit is not None and total_assets is not None and curr_liab is not None:
        capital_employed = total_assets - curr_liab
        if capital_employed > 0:
            metrics.roce = round((ebit / capital_employed) * 100.0, 4)
    if metrics.roce is None:
        # Fallback proxy: Return on Assets if capital employed items are unavailable (e.g. some financials)
        metrics.roce = _to_percent(info.get("returnOnAssets"))

    metrics.operating_margin = _to_percent(info.get("operatingMargins"))
    if metrics.operating_margin is None:
        op_inc = _latest_statement_value(income_stmt, ["Operating Income", "EBIT"])
        tot_rev = _latest_statement_value(income_stmt, ["Total Revenue", "Operating Revenue"])
        if op_inc is not None and tot_rev is not None and tot_rev > 0:
            metrics.operating_margin = round((op_inc / tot_rev) * 100.0, 4)

    metrics.net_margin = _to_percent(info.get("profitMargins"))
    if metrics.net_margin is None:
        net_inc = _latest_statement_value(income_stmt, ["Net Income", "Net Income Common Stockholders"])
        tot_rev = _latest_statement_value(income_stmt, ["Total Revenue", "Operating Revenue"])
        if net_inc is not None and tot_rev is not None and tot_rev > 0:
            metrics.net_margin = round((net_inc / tot_rev) * 100.0, 4)

    metrics.margin_consistency = _compute_margin_consistency(income_stmt)

    # --- Growth ---
    rev_series = _get_statement_series(income_stmt, ["Total Revenue", "Operating Revenue"])
    metrics.revenue_growth = _compute_cagr_or_yoy_percent(rev_series)
    if metrics.revenue_growth is None:
        metrics.revenue_growth = _to_percent(info.get("revenueGrowth"))

    metrics.eps_growth = _to_percent(info.get("earningsGrowth"))
    if metrics.eps_growth is None:
        metrics.eps_growth = _to_percent(info.get("earningsQuarterlyGrowth"))
    if metrics.eps_growth is None:
        eps_series = _get_statement_series(income_stmt, ["Diluted EPS", "Basic EPS", "Net Income"])
        metrics.eps_growth = _compute_cagr_or_yoy_percent(eps_series)

    # --- Balance Sheet & Cash Flow ---
    # yfinance reports debtToEquity as a percentage (e.g. 45.2 means 0.452x). Normalize to ratio.
    raw_de = _clean_float(info.get("debtToEquity"))
    if raw_de is not None:
        metrics.debt_to_equity = round(raw_de / 100.0, 4)
    else:
        total_debt = _latest_statement_value(balance_sheet, ["Total Debt", "Long Term Debt"])
        equity = _latest_statement_value(
            balance_sheet, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
        )
        if total_debt is not None and equity is not None and equity > 0:
            metrics.debt_to_equity = round(total_debt / equity, 4)

    interest_exp = _latest_statement_value(income_stmt, ["Interest Expense", "Interest Expense Non Operating"])
    if ebit is not None and interest_exp is not None:
        abs_int = abs(interest_exp)
        if abs_int > 0:
            metrics.interest_coverage = round(ebit / abs_int, 4)
        elif ebit > 0:
            metrics.interest_coverage = 100.0  # Virtually debt/interest-free

    metrics.free_cash_flow = _clean_float(info.get("freeCashflow"))
    if metrics.free_cash_flow is None:
        ocf = _latest_statement_value(cashflow, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex = _latest_statement_value(cashflow, ["Capital Expenditure", "Purchase Of PPE"])
        if ocf is not None and capex is not None:
            # CapEx in yfinance cashflow is typically negative
            metrics.free_cash_flow = round(ocf + capex if capex < 0 else ocf - capex, 2)
        elif ocf is not None:
            metrics.free_cash_flow = round(ocf, 2)

    # --- Valuation & Ownership ---
    metrics.pe_ratio = _clean_float(info.get("trailingPE")) or _clean_float(info.get("forwardPE"))
    metrics.peg_ratio = _clean_float(info.get("pegRatio")) or _clean_float(info.get("trailingPegRatio"))
    if metrics.peg_ratio is None and metrics.pe_ratio is not None and metrics.eps_growth is not None:
        if metrics.pe_ratio > 0 and metrics.eps_growth > 0:
            metrics.peg_ratio = round(metrics.pe_ratio / metrics.eps_growth, 4)

    metrics.promoter_holding = _to_percent(info.get("heldPercentInsiders"))
    metrics.institutional_holding = _to_percent(info.get("heldPercentInstitutions"))

    return metrics


def fetch_stock_fundamentals(
    constituent: StockConstituent,
    max_retries: int = 2,
    retry_backoff: float = 1.5,
) -> FundamentalMetrics:
    """Fetch fundamentals for a single StockConstituent with retry & error handling."""
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            ticker = yf.Ticker(constituent.yf_symbol)
            metrics = extract_metrics_from_ticker(constituent.symbol, ticker)
            return metrics
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                sleep_s = retry_backoff * (2 ** attempt)
                logger.warning(
                    "Attempt %d/%d failed for %s (%s). Retrying in %.1fs...",
                    attempt + 1,
                    max_retries + 1,
                    constituent.yf_symbol,
                    exc,
                    sleep_s,
                )
                time.sleep(sleep_s)

    return FundamentalMetrics(
        symbol=constituent.symbol,
        fetch_status="error",
        error_message=str(last_exc) if last_exc else "Unknown fetch error",
        fetched_at=datetime.now(timezone.utc).isoformat(),
    )


def fetch_batch_fundamentals(
    constituents: List[StockConstituent],
    delay: float = 0.4,
    max_retries: int = 2,
) -> List[FundamentalMetrics]:
    """Fetch fundamentals for a batch of stocks with rate-limit delay."""
    results: List[FundamentalMetrics] = []
    total = len(constituents)

    for idx, stock in enumerate(constituents, start=1):
        logger.info("[%d/%d] Fetching fundamentals for %s (%s)", idx, total, stock.symbol, stock.yf_symbol)
        metrics = fetch_stock_fundamentals(stock, max_retries=max_retries)
        results.append(metrics)
        if idx < total and delay > 0:
            time.sleep(delay)

    return results
