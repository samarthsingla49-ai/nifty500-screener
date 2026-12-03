"""Signals REST endpoint."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Query, Request

from backend.api.schemas import SignalRecord
from backend.signals.db import get_signals_connection

router = APIRouter(prefix="/api/signals", tags=["signals"])


@router.get("", response_model=List[SignalRecord])
async def list_signals(
    request: Request,
    timeframe: Optional[str] = Query(default=None, description="5m, 15m, 1h, or 1d"),
    signal_type: Optional[str] = Query(default=None),
    min_fundamental_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    volume_confirmed: Optional[bool] = Query(default=None),
    confluence_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
) -> List[SignalRecord]:
    clauses = []
    params: list = []

    if timeframe:
        clauses.append("timeframe = ?")
        params.append(timeframe.strip())

    if signal_type:
        clauses.append("signal_type = ?")
        params.append(signal_type.strip().upper())

    if min_fundamental_score is not None:
        clauses.append("fundamental_score IS NOT NULL AND fundamental_score >= ?")
        params.append(min_fundamental_score)

    if volume_confirmed is not None:
        clauses.append("volume_confirmed = ?")
        params.append(int(volume_confirmed))

    if confluence_only:
        clauses.append("confluence_tag = 'HIGH_CONFLUENCE'")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT id, symbol, timeframe, signal_type, trigger_price,
               volume_ratio, volume_confirmed, fundamental_score,
               confluence_tag, timestamp, mode, created_at
        FROM signals
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
    """
    params.append(limit)

    conn = get_signals_connection(request.app.state.db_path)
    try:
        rows = conn.execute(sql, params).fetchall()
        return [
            SignalRecord(
                id=r["id"],
                symbol=r["symbol"],
                timeframe=r["timeframe"],
                signal_type=r["signal_type"],
                trigger_price=r["trigger_price"],
                volume_ratio=r["volume_ratio"],
                volume_confirmed=bool(r["volume_confirmed"]),
                fundamental_score=r["fundamental_score"],
                confluence_tag=r["confluence_tag"],
                timestamp=r["timestamp"],
                mode=r["mode"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
    finally:
        conn.close()
