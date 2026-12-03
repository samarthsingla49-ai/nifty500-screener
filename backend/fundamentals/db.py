"""SQLite persistence layer for the Nifty 500 Fundamental Engine."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.fundamentals.fetcher import FundamentalMetrics
from backend.fundamentals.scorer import FundamentalScoreResult
from backend.fundamentals.universe import StockConstituent

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "screener.db"

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stocks (
    symbol TEXT PRIMARY KEY,
    company_name TEXT NOT NULL,
    industry TEXT,
    isin TEXT,
    yf_sector TEXT,
    yf_industry TEXT,
    is_financial_sector INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fundamental_metrics (
    symbol TEXT PRIMARY KEY REFERENCES stocks(symbol) ON DELETE CASCADE,
    roe REAL,
    roce REAL,
    operating_margin REAL,
    net_margin REAL,
    margin_consistency REAL,
    revenue_growth REAL,
    eps_growth REAL,
    debt_to_equity REAL,
    interest_coverage REAL,
    free_cash_flow REAL,
    pe_ratio REAL,
    peg_ratio REAL,
    promoter_holding REAL,
    institutional_holding REAL,
    market_cap REAL,
    fetch_status TEXT NOT NULL,
    error_message TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fundamental_scores (
    symbol TEXT PRIMARY KEY REFERENCES stocks(symbol) ON DELETE CASCADE,
    total_score REAL NOT NULL,
    profitability_score REAL NOT NULL,
    growth_score REAL NOT NULL,
    balance_sheet_score REAL NOT NULL,
    valuation_score REAL NOT NULL,
    profitability_pass INTEGER NOT NULL,
    growth_pass INTEGER NOT NULL,
    balance_sheet_pass INTEGER NOT NULL,
    valuation_pass INTEGER NOT NULL,
    is_financial_sector INTEGER NOT NULL,
    missing_metrics_count INTEGER NOT NULL,
    scored_at TEXT NOT NULL
);
"""


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Open a SQLite connection and ensure schema is initialized."""
    target = Path(db_path) if db_path else DEFAULT_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(_SCHEMA_SQL)
    return conn


def upsert_stock_result(
    conn: sqlite3.Connection,
    constituent: StockConstituent,
    metrics: FundamentalMetrics,
    score: FundamentalScoreResult,
) -> None:
    """Insert or update a stock's metadata, fundamental metrics, and score."""
    now_iso = datetime.now(timezone.utc).isoformat()

    with conn:
        conn.execute(
            """
            INSERT INTO stocks (
                symbol, company_name, industry, isin,
                yf_sector, yf_industry, is_financial_sector, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                company_name = excluded.company_name,
                industry = excluded.industry,
                isin = excluded.isin,
                yf_sector = excluded.yf_sector,
                yf_industry = excluded.yf_industry,
                is_financial_sector = excluded.is_financial_sector,
                updated_at = excluded.updated_at
            """,
            (
                constituent.symbol,
                constituent.company_name,
                constituent.industry,
                constituent.isin,
                metrics.yf_sector,
                metrics.yf_industry,
                int(score.is_financial_sector),
                now_iso,
            ),
        )

        conn.execute(
            """
            INSERT INTO fundamental_metrics (
                symbol, roe, roce, operating_margin, net_margin, margin_consistency,
                revenue_growth, eps_growth, debt_to_equity, interest_coverage,
                free_cash_flow, pe_ratio, peg_ratio, promoter_holding,
                institutional_holding, market_cap, fetch_status, error_message, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                roe = excluded.roe,
                roce = excluded.roce,
                operating_margin = excluded.operating_margin,
                net_margin = excluded.net_margin,
                margin_consistency = excluded.margin_consistency,
                revenue_growth = excluded.revenue_growth,
                eps_growth = excluded.eps_growth,
                debt_to_equity = excluded.debt_to_equity,
                interest_coverage = excluded.interest_coverage,
                free_cash_flow = excluded.free_cash_flow,
                pe_ratio = excluded.pe_ratio,
                peg_ratio = excluded.peg_ratio,
                promoter_holding = excluded.promoter_holding,
                institutional_holding = excluded.institutional_holding,
                market_cap = excluded.market_cap,
                fetch_status = excluded.fetch_status,
                error_message = excluded.error_message,
                fetched_at = excluded.fetched_at
            """,
            (
                metrics.symbol,
                metrics.roe,
                metrics.roce,
                metrics.operating_margin,
                metrics.net_margin,
                metrics.margin_consistency,
                metrics.revenue_growth,
                metrics.eps_growth,
                metrics.debt_to_equity,
                metrics.interest_coverage,
                metrics.free_cash_flow,
                metrics.pe_ratio,
                metrics.peg_ratio,
                metrics.promoter_holding,
                metrics.institutional_holding,
                metrics.market_cap,
                metrics.fetch_status,
                metrics.error_message,
                metrics.fetched_at or now_iso,
            ),
        )

        conn.execute(
            """
            INSERT INTO fundamental_scores (
                symbol, total_score, profitability_score, growth_score,
                balance_sheet_score, valuation_score, profitability_pass,
                growth_pass, balance_sheet_pass, valuation_pass,
                is_financial_sector, missing_metrics_count, scored_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                total_score = excluded.total_score,
                profitability_score = excluded.profitability_score,
                growth_score = excluded.growth_score,
                balance_sheet_score = excluded.balance_sheet_score,
                valuation_score = excluded.valuation_score,
                profitability_pass = excluded.profitability_pass,
                growth_pass = excluded.growth_pass,
                balance_sheet_pass = excluded.balance_sheet_pass,
                valuation_pass = excluded.valuation_pass,
                is_financial_sector = excluded.is_financial_sector,
                missing_metrics_count = excluded.missing_metrics_count,
                scored_at = excluded.scored_at
            """,
            (
                score.symbol,
                score.total_score,
                score.profitability_score,
                score.growth_score,
                score.balance_sheet_score,
                score.valuation_score,
                int(score.profitability_pass),
                int(score.growth_pass),
                int(score.balance_sheet_pass),
                int(score.valuation_pass),
                int(score.is_financial_sector),
                score.missing_metrics_count,
                score.scored_at,
            ),
        )


def get_top_scored_stocks(
    conn: sqlite3.Connection,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """Query top N scored stocks joined with constituent metadata and key metrics."""
    cursor = conn.execute(
        """
        SELECT
            s.symbol,
            s.company_name,
            s.industry,
            sc.total_score,
            sc.profitability_score,
            sc.growth_score,
            sc.balance_sheet_score,
            sc.valuation_score,
            sc.profitability_pass,
            sc.growth_pass,
            sc.balance_sheet_pass,
            sc.valuation_pass,
            sc.is_financial_sector,
            sc.missing_metrics_count,
            m.roe,
            m.roce,
            m.revenue_growth,
            m.eps_growth,
            m.debt_to_equity,
            m.pe_ratio
        FROM fundamental_scores sc
        JOIN stocks s ON s.symbol = sc.symbol
        JOIN fundamental_metrics m ON m.symbol = sc.symbol
        ORDER BY sc.total_score DESC, sc.missing_metrics_count ASC, s.symbol ASC
        LIMIT ?
        """,
        (limit,),
    )
    return [dict(row) for row in cursor.fetchall()]
