"""Sector-aware 0-100 Fundamental Scorer for Nifty 500 stocks."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from backend.fundamentals.fetcher import FundamentalMetrics

FINANCIAL_KEYWORDS = (
    "financial",
    "bank",
    "banking",
    "nbfc",
    "insurance",
    "capital market",
    "lending",
    "credit",
    "housing finance",
    "asset management",
)


@dataclass(frozen=True)
class FundamentalScoreResult:
    """Scored fundamental output for a single stock."""

    symbol: str
    total_score: float
    profitability_score: float
    growth_score: float
    balance_sheet_score: float
    valuation_score: float

    profitability_pass: bool
    growth_pass: bool
    balance_sheet_pass: bool
    valuation_pass: bool

    is_financial_sector: bool
    missing_metrics_count: int
    scored_at: str


def _is_finite(val: Any) -> bool:
    """Return True if val is a finite number."""
    if val is None:
        return False
    try:
        num = float(val)
    except (TypeError, ValueError):
        return False
    return not (math.isnan(num) or math.isinf(num))


def is_financial_sector(
    nse_industry: Optional[str] = None,
    yf_sector: Optional[str] = None,
    yf_industry: Optional[str] = None,
) -> bool:
    """Determine if a stock belongs to Financial Services / Banking."""
    combined = " ".join(
        part.strip().lower()
        for part in (nse_industry, yf_sector, yf_industry)
        if part and str(part).strip()
    )
    return any(keyword in combined for keyword in FINANCIAL_KEYWORDS)


def _scale_up(value: Optional[float], low: float, target: float, max_pts: float) -> float:
    """Linearly scale a higher-is-better metric from [low, target] to [0, max_pts]."""
    if not _is_finite(value):
        return 0.0
    v = float(value)
    if v <= low:
        return 0.0
    if v >= target:
        return max_pts
    return max_pts * ((v - low) / (target - low))


def _scale_down(value: Optional[float], ideal: float, worst: float, max_pts: float, min_valid: float = 0.0) -> float:
    """Linearly scale a lower-is-better metric from [ideal, worst] to [max_pts, 0]."""
    if not _is_finite(value):
        return 0.0
    v = float(value)
    if v < min_valid:
        return 0.0
    if v <= ideal:
        return max_pts
    if v >= worst:
        return 0.0
    return max_pts * ((worst - v) / (worst - ideal))


def _score_margins(metrics: FundamentalMetrics, max_pts: float) -> float:
    """Score margin quality and consistency."""
    op_pts = _scale_up(metrics.operating_margin, low=0.0, target=18.0, max_pts=max_pts * 0.4)
    net_pts = _scale_up(metrics.net_margin, low=0.0, target=12.0, max_pts=max_pts * 0.3)

    if _is_finite(metrics.margin_consistency):
        cons_pts = max(0.0, min(1.0, float(metrics.margin_consistency))) * (max_pts * 0.3)
    elif _is_finite(metrics.operating_margin) and _is_finite(metrics.net_margin):
        # Fallback if multi-year consistency isn't available: positive both margins
        both_pos = 1.0 if (float(metrics.operating_margin) > 0 and float(metrics.net_margin) > 0) else 0.0
        cons_pts = both_pos * (max_pts * 0.3)
    else:
        cons_pts = 0.0

    return op_pts + net_pts + cons_pts


def _score_ownership(metrics: FundamentalMetrics, max_pts: float) -> float:
    """Score promoter + institutional backing."""
    prom = float(metrics.promoter_holding) if _is_finite(metrics.promoter_holding) else None
    inst = float(metrics.institutional_holding) if _is_finite(metrics.institutional_holding) else None

    if prom is None and inst is None:
        return 0.0

    # Strong backing: promoter >= 40% or combined promoter + institutional >= 60%
    prom_pts = _scale_up(prom, low=15.0, target=50.0, max_pts=max_pts * 0.6) if prom is not None else 0.0
    inst_pts = _scale_up(inst, low=5.0, target=30.0, max_pts=max_pts * 0.4) if inst is not None else 0.0
    return prom_pts + inst_pts


def score_fundamentals(
    metrics: FundamentalMetrics,
    nse_industry: Optional[str] = None,
) -> FundamentalScoreResult:
    """Compute a 0-100 Fundamental Score and pillar pass/fail flags."""
    financial = is_financial_sector(nse_industry, metrics.yf_sector, metrics.yf_industry)

    # Count missing key metrics for transparency
    tracked_fields = [
        metrics.roe,
        metrics.roce,
        metrics.operating_margin,
        metrics.net_margin,
        metrics.revenue_growth,
        metrics.eps_growth,
        metrics.free_cash_flow,
        metrics.pe_ratio,
        metrics.peg_ratio,
        metrics.promoter_holding,
        metrics.institutional_holding,
    ]
    if not financial:
        tracked_fields.extend([metrics.debt_to_equity, metrics.interest_coverage])

    missing_count = sum(1 for val in tracked_fields if not _is_finite(val))

    if financial:
        # Redistributed weights for Financial Services / Banking (total = 100.0)
        # Profitability (31.0): ROE 16.0, ROCE/ROA 10.0, Margins 5.0
        roe_score = _scale_up(metrics.roe, low=5.0, target=16.0, max_pts=16.0)
        roce_score = _scale_up(metrics.roce, low=1.0, target=15.0, max_pts=10.0)
        margin_score = _score_margins(metrics, max_pts=5.0)
        profitability_score = roe_score + roce_score + margin_score
        profitability_pass = profitability_score >= (31.0 * 0.6)

        # Growth (31.0): Revenue growth 12.5, EPS/Profit growth 18.5
        rev_score = _scale_up(metrics.revenue_growth, low=0.0, target=15.0, max_pts=12.5)
        eps_score = _scale_up(metrics.eps_growth, low=0.0, target=18.0, max_pts=18.5)
        growth_score = rev_score + eps_score
        growth_pass = growth_score >= (31.0 * 0.6)

        # Balance Sheet & Cash Flow (7.5): Exempt D/E & Interest Coverage; evaluate FCF
        fcf_positive = _is_finite(metrics.free_cash_flow) and float(metrics.free_cash_flow) > 0
        balance_sheet_score = 7.5 if fcf_positive else 0.0
        balance_sheet_pass = fcf_positive

        # Valuation & Ownership (30.5): P/E 11.0, PEG 9.5, Ownership 10.0
        pe_score = _scale_down(metrics.pe_ratio, ideal=18.0, worst=38.0, max_pts=11.0, min_valid=0.01)
        peg_score = _scale_down(metrics.peg_ratio, ideal=1.2, worst=2.5, max_pts=9.5, min_valid=0.01)
        own_score = _score_ownership(metrics, max_pts=10.0)
        valuation_score = pe_score + peg_score + own_score
        valuation_pass = valuation_score >= (30.5 * 0.6)
    else:
        # Standard weights (25.0 per pillar, total = 100.0)
        # 1. Profitability (25.0): ROE > 15% (10.0), ROCE > 15-20% (10.0), Margins (5.0)
        roe_score = _scale_up(metrics.roe, low=5.0, target=18.0, max_pts=10.0)
        roce_score = _scale_up(metrics.roce, low=5.0, target=20.0, max_pts=10.0)
        margin_score = _score_margins(metrics, max_pts=5.0)
        profitability_score = roe_score + roce_score + margin_score
        profitability_pass = profitability_score >= 15.0

        # 2. Growth (25.0): Revenue growth > 10-15% (12.5), positive EPS growth (12.5)
        rev_score = _scale_up(metrics.revenue_growth, low=0.0, target=15.0, max_pts=12.5)
        eps_score = _scale_up(metrics.eps_growth, low=0.0, target=15.0, max_pts=12.5)
        growth_score = rev_score + eps_score
        growth_pass = growth_score >= 15.0

        # 3. Balance Sheet & Cash Flow (25.0): D/E < 1.0 (10.0), Int Cov > 3x (7.5), FCF > 0 (7.5)
        de_score = _scale_down(metrics.debt_to_equity, ideal=0.3, worst=1.5, max_pts=10.0, min_valid=0.0)
        ic_score = _scale_up(metrics.interest_coverage, low=1.0, target=5.0, max_pts=7.5)
        fcf_positive = _is_finite(metrics.free_cash_flow) and float(metrics.free_cash_flow) > 0
        fcf_score = 7.5 if fcf_positive else 0.0
        balance_sheet_score = de_score + ic_score + fcf_score
        balance_sheet_pass = balance_sheet_score >= 15.0

        # 4. Valuation & Ownership (25.0): P/E (8.0), PEG (7.0), Ownership (10.0)
        pe_score = _scale_down(metrics.pe_ratio, ideal=22.0, worst=50.0, max_pts=8.0, min_valid=0.01)
        peg_score = _scale_down(metrics.peg_ratio, ideal=1.2, worst=2.8, max_pts=7.0, min_valid=0.01)
        own_score = _score_ownership(metrics, max_pts=10.0)
        valuation_score = pe_score + peg_score + own_score
        valuation_pass = valuation_score >= 15.0

    total_score = profitability_score + growth_score + balance_sheet_score + valuation_score
    total_score = max(0.0, min(100.0, total_score))

    return FundamentalScoreResult(
        symbol=metrics.symbol,
        total_score=round(total_score, 2),
        profitability_score=round(profitability_score, 2),
        growth_score=round(growth_score, 2),
        balance_sheet_score=round(balance_sheet_score, 2),
        valuation_score=round(valuation_score, 2),
        profitability_pass=bool(profitability_pass),
        growth_pass=bool(growth_pass),
        balance_sheet_pass=bool(balance_sheet_pass),
        valuation_pass=bool(valuation_pass),
        is_financial_sector=financial,
        missing_metrics_count=missing_count,
        scored_at=datetime.now(timezone.utc).isoformat(),
    )
