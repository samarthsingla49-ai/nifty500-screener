"""Pydantic schemas for FastAPI REST endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from backend.market_data.feeds.base import FeedMode


class HealthResponse(BaseModel):
    status: str
    mode: FeedMode
    running: bool
    tracked_stocks: int
    upstox_configured: bool
    last_tick_at: Optional[datetime] = None
    fallback_reason: Optional[str] = None
    status_message: Optional[str] = None


class FundamentalSummary(BaseModel):
    symbol: str
    company_name: str
    industry: Optional[str] = None
    isin: Optional[str] = None
    is_financial_sector: bool
    total_score: float
    profitability_score: float
    growth_score: float
    balance_sheet_score: float
    valuation_score: float
    profitability_pass: bool
    growth_pass: bool
    balance_sheet_pass: bool
    valuation_pass: bool
    roe: Optional[float] = None
    roce: Optional[float] = None
    revenue_growth: Optional[float] = None
    eps_growth: Optional[float] = None
    debt_to_equity: Optional[float] = None
    pe_ratio: Optional[float] = None


class FundamentalDetailResponse(FundamentalSummary):
    yf_sector: Optional[str] = None
    yf_industry: Optional[str] = None
    operating_margin: Optional[float] = None
    net_margin: Optional[float] = None
    margin_consistency: Optional[float] = None
    interest_coverage: Optional[float] = None
    free_cash_flow: Optional[float] = None
    peg_ratio: Optional[float] = None
    promoter_holding: Optional[float] = None
    institutional_holding: Optional[float] = None
    market_cap: Optional[float] = None
    missing_metrics_count: int = 0
    scored_at: Optional[str] = None


class SignalRecord(BaseModel):
    id: int
    symbol: str
    timeframe: str
    signal_type: str
    trigger_price: float
    volume_ratio: float
    volume_confirmed: bool
    fundamental_score: Optional[float] = None
    confluence_tag: str
    timestamp: str
    mode: str
    created_at: str


class ModeSwitchRequest(BaseModel):
    mode: FeedMode
    volume_threshold: float = Field(default=1.5, ge=0.1, le=20.0)
    replay_speed: float = Field(default=25.0, ge=0.0, le=500.0)
    stock_limit: int = Field(default=50, ge=1, le=500)


class ModeSwitchResponse(BaseModel):
    requested_mode: FeedMode
    active_mode: FeedMode
    running: bool
    volume_threshold: float
    upstox_configured: bool
    fallback_reason: Optional[str] = None
