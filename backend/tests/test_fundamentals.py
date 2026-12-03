"""Unit tests for the Nifty 500 Fundamental Engine."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from backend.fundamentals.db import get_connection, get_top_scored_stocks, upsert_stock_result
from backend.fundamentals.fetcher import FundamentalMetrics
from backend.fundamentals.scorer import score_fundamentals
from backend.fundamentals.universe import StockConstituent, load_nifty500_universe


def test_normal_stock_scoring_strong_vs_weak() -> None:
    """Strong non-financial stock passes all 4 pillars; weak stock fails."""
    strong = FundamentalMetrics(
        symbol="STRONGIND",
        yf_sector="Industrials",
        yf_industry="Specialty Industrial Machinery",
        roe=22.0,
        roce=24.0,
        operating_margin=20.0,
        net_margin=14.0,
        margin_consistency=0.95,
        revenue_growth=18.0,
        eps_growth=20.0,
        debt_to_equity=0.2,
        interest_coverage=12.0,
        free_cash_flow=5_000_000_000.0,
        pe_ratio=20.0,
        peg_ratio=1.0,
        promoter_holding=55.0,
        institutional_holding=30.0,
    )
    strong_res = score_fundamentals(strong, nse_industry="Capital Goods")

    assert strong_res.is_financial_sector is False
    assert strong_res.total_score >= 90.0
    assert strong_res.profitability_pass is True
    assert strong_res.growth_pass is True
    assert strong_res.balance_sheet_pass is True
    assert strong_res.valuation_pass is True
    assert strong_res.missing_metrics_count == 0

    weak = FundamentalMetrics(
        symbol="WEAKCO",
        yf_sector="Consumer Cyclical",
        yf_industry="Apparel",
        roe=3.0,
        roce=4.0,
        operating_margin=2.0,
        net_margin=-1.0,
        margin_consistency=0.2,
        revenue_growth=-5.0,
        eps_growth=-10.0,
        debt_to_equity=2.5,
        interest_coverage=0.8,
        free_cash_flow=-100_000_000.0,
        pe_ratio=80.0,
        peg_ratio=5.0,
        promoter_holding=10.0,
        institutional_holding=2.0,
    )
    weak_res = score_fundamentals(weak, nse_industry="Textiles")

    assert weak_res.is_financial_sector is False
    assert weak_res.total_score < 20.0
    assert weak_res.profitability_pass is False
    assert weak_res.growth_pass is False
    assert weak_res.balance_sheet_pass is False
    assert weak_res.valuation_pass is False


def test_banking_financial_sector_exception() -> None:
    """Financial/Banking stocks should not be penalized for high D/E or low Interest Coverage."""
    bank_metrics = FundamentalMetrics(
        symbol="HDFCBANK",
        yf_sector="Financial Services",
        yf_industry="Banks - Regional",
        roe=17.5,
        roce=2.0,  # ROA proxy for banks is typically 1.5-2.5%
        operating_margin=25.0,
        net_margin=18.0,
        margin_consistency=0.95,
        revenue_growth=16.0,
        eps_growth=18.5,
        debt_to_equity=7.5,  # High leverage normal for banks
        interest_coverage=1.1,  # Low coverage normal for banks
        free_cash_flow=120_000_000_000.0,
        pe_ratio=17.0,
        peg_ratio=1.0,
        promoter_holding=25.0,
        institutional_holding=55.0,
    )

    bank_score = score_fundamentals(bank_metrics, nse_industry="Financial Services")
    assert bank_score.is_financial_sector is True
    assert bank_score.total_score >= 80.0
    assert bank_score.profitability_pass is True
    assert bank_score.growth_pass is True
    assert bank_score.balance_sheet_pass is True
    assert bank_score.valuation_pass is True

    # Compare against standard scoring of the same leverage profile:
    # Under standard rules, D/E=7.5 and IC=1.1 would wipe out 17.5 points of Balance Sheet score.
    non_bank_score = score_fundamentals(bank_metrics, nse_industry="Industrials")
    # Force non-financial by clearing yf_sector/yf_industry
    non_fin_copy = FundamentalMetrics(
        **{**bank_metrics.__dict__, "yf_sector": "Industrials", "yf_industry": "Manufacturing"}
    )
    std_score = score_fundamentals(non_fin_copy, nse_industry="Capital Goods")
    assert std_score.is_financial_sector is False
    assert bank_score.total_score > std_score.total_score


def test_missing_and_nan_fields_handled_gracefully() -> None:
    """Missing, NaN, and Inf values must not crash and must produce bounded scores."""
    nan_metrics = FundamentalMetrics(
        symbol="NANSTOCK",
        roe=float("nan"),
        roce=np.nan,
        operating_margin=float("inf"),
        net_margin=float("-inf"),
        margin_consistency=None,
        revenue_growth=None,
        eps_growth=float("nan"),
        debt_to_equity=None,
        interest_coverage=float("nan"),
        free_cash_flow=None,
        pe_ratio=float("nan"),
        peg_ratio=None,
        promoter_holding=None,
        institutional_holding=float("nan"),
    )

    res = score_fundamentals(nan_metrics, nse_industry="Information Technology")
    assert 0.0 <= res.total_score <= 100.0
    assert res.total_score == 0.0
    assert not math.isnan(res.total_score)
    assert res.missing_metrics_count == 13
    assert res.profitability_pass is False
    assert res.growth_pass is False
    assert res.balance_sheet_pass is False
    assert res.valuation_pass is False


def test_sqlite_roundtrip_and_universe_cache(tmp_path: Path) -> None:
    """Verify SQLite upsert/query and local CSV cache fallback."""
    csv_path = tmp_path / "ind_nifty500list.csv"
    csv_path.write_text(
        "Company Name,Industry,Symbol,Series,ISIN Code\n"
        "Tata Consultancy Services Ltd.,Information Technology,TCS,EQ,INE467B01029\n"
        "HDFC Bank Ltd.,Financial Services,HDFCBANK,EQ,INE040A01034\n",
        encoding="utf-8",
    )

    stocks = load_nifty500_universe(cache_path=csv_path, force_cache=True)
    assert len(stocks) == 2
    assert stocks[0].yf_symbol == "TCS.NS"
    assert stocks[1].industry == "Financial Services"

    db_path = tmp_path / "test_screener.db"
    conn = get_connection(db_path)
    try:
        for stock in stocks:
            m = FundamentalMetrics(
                symbol=stock.symbol,
                roe=20.0,
                roce=22.0,
                revenue_growth=14.0,
                eps_growth=15.0,
                debt_to_equity=0.1 if stock.symbol == "TCS" else 6.0,
                interest_coverage=25.0 if stock.symbol == "TCS" else 1.2,
                free_cash_flow=1000.0,
                pe_ratio=25.0,
                peg_ratio=1.4,
                promoter_holding=60.0,
                institutional_holding=25.0,
            )
            sc = score_fundamentals(m, nse_industry=stock.industry)
            upsert_stock_result(conn, stock, m, sc)

        top = get_top_scored_stocks(conn, limit=10)
        assert len(top) == 2
        assert all(0.0 <= row["total_score"] <= 100.0 for row in top)
    finally:
        conn.close()
