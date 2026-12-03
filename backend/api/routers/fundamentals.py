"""Fundamentals REST endpoints."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from backend.api.schemas import FundamentalDetailResponse, FundamentalSummary
from backend.signals.db import get_signals_connection

router = APIRouter(prefix="/api/fundamentals", tags=["fundamentals"])

_SORT_COLUMNS = {
    "total_score": "sc.total_score DESC",
    "roe": "COALESCE(m.roe, -9999) DESC",
    "roce": "COALESCE(m.roce, -9999) DESC",
    "revenue_growth": "COALESCE(m.revenue_growth, -9999) DESC",
    "pe_ratio": "COALESCE(m.pe_ratio, 999999) ASC",
    "symbol": "s.symbol ASC",
}


@router.get("", response_model=List[FundamentalSummary])
async def list_fundamentals(
    request: Request,
    sector: Optional[str] = Query(default=None, description="Filter by NSE industry/sector substring"),
    min_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    search: Optional[str] = Query(default=None, description="Search by symbol or company name"),
    sort_by: str = Query(default="total_score", description="Sort field"),
    limit: int = Query(default=100, ge=1, le=500),
) -> List[FundamentalSummary]:
    order_clause = _SORT_COLUMNS.get(sort_by, _SORT_COLUMNS["total_score"])
    clauses = []
    params: list = []

    if sector:
        clauses.append("(LOWER(COALESCE(s.industry, '')) LIKE ? OR LOWER(COALESCE(s.yf_sector, '')) LIKE ?)")
        like_sec = f"%{sector.strip().lower()}%"
        params.extend([like_sec, like_sec])

    if min_score is not None:
        clauses.append("sc.total_score >= ?")
        params.append(min_score)

    if search:
        clauses.append("(LOWER(s.symbol) LIKE ? OR LOWER(s.company_name) LIKE ?)")
        like_q = f"%{search.strip().lower()}%"
        params.extend([like_q, like_q])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT
            s.symbol, s.company_name, s.industry, s.isin, s.is_financial_sector,
            sc.total_score, sc.profitability_score, sc.growth_score,
            sc.balance_sheet_score, sc.valuation_score,
            sc.profitability_pass, sc.growth_pass,
            sc.balance_sheet_pass, sc.valuation_pass,
            m.roe, m.roce, m.revenue_growth, m.eps_growth, m.debt_to_equity, m.pe_ratio
        FROM fundamental_scores sc
        JOIN stocks s ON s.symbol = sc.symbol
        JOIN fundamental_metrics m ON m.symbol = sc.symbol
        {where_sql}
        ORDER BY {order_clause}, s.symbol ASC
        LIMIT ?
    """
    params.append(limit)

    conn = get_signals_connection(request.app.state.db_path)
    try:
        rows = conn.execute(sql, params).fetchall()
        return [
            FundamentalSummary(
                symbol=r["symbol"],
                company_name=r["company_name"],
                industry=r["industry"],
                isin=r["isin"],
                is_financial_sector=bool(r["is_financial_sector"]),
                total_score=r["total_score"],
                profitability_score=r["profitability_score"],
                growth_score=r["growth_score"],
                balance_sheet_score=r["balance_sheet_score"],
                valuation_score=r["valuation_score"],
                profitability_pass=bool(r["profitability_pass"]),
                growth_pass=bool(r["growth_pass"]),
                balance_sheet_pass=bool(r["balance_sheet_pass"]),
                valuation_pass=bool(r["valuation_pass"]),
                roe=r["roe"],
                roce=r["roce"],
                revenue_growth=r["revenue_growth"],
                eps_growth=r["eps_growth"],
                debt_to_equity=r["debt_to_equity"],
                pe_ratio=r["pe_ratio"],
            )
            for r in rows
        ]
    finally:
        conn.close()


@router.get("/{symbol}", response_model=FundamentalDetailResponse)
async def get_fundamental_detail(request: Request, symbol: str) -> FundamentalDetailResponse:
    sym = symbol.strip().upper()
    conn = get_signals_connection(request.app.state.db_path)
    try:
        row = conn.execute(
            """
            SELECT
                s.symbol, s.company_name, s.industry, s.isin, s.yf_sector, s.yf_industry,
                s.is_financial_sector,
                sc.total_score, sc.profitability_score, sc.growth_score,
                sc.balance_sheet_score, sc.valuation_score,
                sc.profitability_pass, sc.growth_pass,
                sc.balance_sheet_pass, sc.valuation_pass,
                sc.missing_metrics_count, sc.scored_at,
                m.roe, m.roce, m.operating_margin, m.net_margin, m.margin_consistency,
                m.revenue_growth, m.eps_growth, m.debt_to_equity, m.interest_coverage,
                m.free_cash_flow, m.pe_ratio, m.peg_ratio,
                m.promoter_holding, m.institutional_holding, m.market_cap
            FROM fundamental_scores sc
            JOIN stocks s ON s.symbol = sc.symbol
            JOIN fundamental_metrics m ON m.symbol = sc.symbol
            WHERE s.symbol = ?
            """,
            (sym,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Stock '{sym}' not found in screener database")

        return FundamentalDetailResponse(
            symbol=row["symbol"],
            company_name=row["company_name"],
            industry=row["industry"],
            isin=row["isin"],
            yf_sector=row["yf_sector"],
            yf_industry=row["yf_industry"],
            is_financial_sector=bool(row["is_financial_sector"]),
            total_score=row["total_score"],
            profitability_score=row["profitability_score"],
            growth_score=row["growth_score"],
            balance_sheet_score=row["balance_sheet_score"],
            valuation_score=row["valuation_score"],
            profitability_pass=bool(row["profitability_pass"]),
            growth_pass=bool(row["growth_pass"]),
            balance_sheet_pass=bool(row["balance_sheet_pass"]),
            valuation_pass=bool(row["valuation_pass"]),
            roe=row["roe"],
            roce=row["roce"],
            operating_margin=row["operating_margin"],
            net_margin=row["net_margin"],
            margin_consistency=row["margin_consistency"],
            revenue_growth=row["revenue_growth"],
            eps_growth=row["eps_growth"],
            debt_to_equity=row["debt_to_equity"],
            interest_coverage=row["interest_coverage"],
            free_cash_flow=row["free_cash_flow"],
            pe_ratio=row["pe_ratio"],
            peg_ratio=row["peg_ratio"],
            promoter_holding=row["promoter_holding"],
            institutional_holding=row["institutional_holding"],
            market_cap=row["market_cap"],
            missing_metrics_count=row["missing_metrics_count"],
            scored_at=row["scored_at"],
        )
    finally:
        conn.close()
