"""Unit tests for Part 2: SMA Crossover Engine, Volume Confirmation, and Replay Buffer."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List

from backend.fundamentals.fetcher import FundamentalMetrics
from backend.fundamentals.scorer import score_fundamentals
from backend.fundamentals.universe import StockConstituent
from backend.fundamentals.db import upsert_stock_result
from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.models import Candle
from backend.signals.db import get_fundamental_scores_map, get_recent_signals, get_signals_connection, insert_signal
from backend.signals.engine import (
    SIGNAL_BEARISH_5_20,
    SIGNAL_BULLISH_5_20,
    SIGNAL_DEATH_CROSS,
    SIGNAL_GOLDEN_CROSS,
    SignalEngine,
)


def _make_candles(closes: List[float], volumes: List[float] | None = None) -> List[Candle]:
    """Create sequential 5m Candle objects from close prices and optional volumes."""
    start = datetime(2026, 11, 1, 9, 15, tzinfo=timezone.utc)
    vols = volumes if volumes is not None else [1000.0] * len(closes)
    return [
        Candle(
            timestamp=start + timedelta(minutes=5 * i),
            open=c,
            high=c * 1.01,
            low=c * 0.99,
            close=c,
            volume=vols[i],
        )
        for i, c in enumerate(closes)
    ]


def test_5_20_bullish_and_bearish_crossover_no_duplicates() -> None:
    """Detect exact 5/20 bullish & bearish transitions without re-triggering on next candle."""
    engine = SignalEngine(volume_threshold=1.5)

    # 20 flat candles at 100.0 -> SMA5=100, SMA20=100
    closes = [100.0] * 20
    # Candle 21: jump to 110 -> prev_sma5=100 <= prev_sma20=100, curr_sma5=102 > curr_sma20=100.5
    closes.append(110.0)
    candles = _make_candles(closes)

    events = engine.evaluate("TCS", "5m", candles)
    assert len(events) == 1
    assert events[0].signal_type == SIGNAL_BULLISH_5_20

    # Candle 22: stays at 110 -> SMA5 > SMA20 continues, must NOT trigger again
    closes.append(110.0)
    events_next = engine.evaluate("TCS", "5m", _make_candles(closes))
    assert events_next == []

    # Now drive SMA5 below SMA20 cleanly:
    # Add several candles at 110 so SMA5 == 110 and SMA20 rises toward 110, then drop sharply
    closes_bear = [100.0] * 15 + [110.0] * 20
    # At index -1, SMA5 = 110, SMA20 = 110 (since last 20 are 110)
    # Next candle drops to 90 -> prev_sma5=110 >= prev_sma20=110, curr_sma5=106 < curr_sma20=109
    closes_bear.append(90.0)
    events_bear = engine.evaluate("TCS", "5m", _make_candles(closes_bear))
    assert len(events_bear) == 1
    assert events_bear[0].signal_type == SIGNAL_BEARISH_5_20

    # Next candle stays at 90 -> must NOT duplicate bearish trigger
    closes_bear.append(90.0)
    assert engine.evaluate("TCS", "5m", _make_candles(closes_bear)) == []


def test_50_200_golden_and_death_cross() -> None:
    """Detect exact 50/200 Golden Cross and Death Cross transitions."""
    engine = SignalEngine()

    # Build 200 candles where SMA50 <= SMA200, then push 50-bar window above 200-bar window:
    # First 150 candles at 120.0, next 50 candles at 80.0:
    # At len=200: SMA50 = 80.0, SMA200 = (150*120 + 50*80)/200 = 110.0
    # Wait: to cross on candle 201, we need prev_sma50 <= prev_sma200 and curr_sma50 > curr_sma200.
    # Use 150 candles at 100.0, then 49 candles at 100.0, 1 candle at 100.0 -> both 100.0 at 200.
    # On candle 201, close = 150.0 -> prev_sma50=100 <= prev_sma200=100, curr_sma50=101 > curr_sma200=100.25
    golden_closes = [100.0] * 200 + [150.0]
    golden_events = engine.evaluate("INFY", "1d", _make_candles(golden_closes))
    sig_types = {e.signal_type for e in golden_events}
    assert SIGNAL_GOLDEN_CROSS in sig_types

    # Death Cross: 200 candles at 100.0, then candle 201 drops to 50.0
    # prev_sma50=100 >= prev_sma200=100, curr_sma50=99 < curr_sma200=99.75
    death_closes = [100.0] * 200 + [50.0]
    death_events = engine.evaluate("INFY", "1d", _make_candles(death_closes))
    death_types = {e.signal_type for e in death_events}
    assert SIGNAL_DEATH_CROSS in death_types


def test_volume_confirmation_and_zero_volume_edge_case() -> None:
    """Verify volume_ratio calculation and zero average volume safety."""
    engine = SignalEngine(volume_threshold=1.5)

    # 20 candles with volume 1000, 21st candle with volume 1600 -> ratio 1.6 >= 1.5
    closes = [100.0] * 20 + [110.0]
    vols_confirmed = [1000.0] * 20 + [1600.0]
    ev_conf = engine.evaluate("RELIANCE", "15m", _make_candles(closes, vols_confirmed))
    assert len(ev_conf) == 1
    assert ev_conf[0].volume_ratio == 1.6
    assert ev_conf[0].volume_confirmed is True

    # 21st candle with volume 1200 -> ratio 1.2 < 1.5
    vols_low = [1000.0] * 20 + [1200.0]
    ev_low = engine.evaluate("RELIANCE", "15m", _make_candles(closes, vols_low))
    assert len(ev_low) == 1
    assert ev_low[0].volume_ratio == 1.2
    assert ev_low[0].volume_confirmed is False

    # Zero average volume edge case -> must not raise ZeroDivisionError
    vols_zero = [0.0] * 20 + [500.0]
    ev_zero = engine.evaluate("RELIANCE", "15m", _make_candles(closes, vols_zero))
    assert len(ev_zero) == 1
    assert ev_zero[0].volume_ratio == 0.0
    assert ev_zero[0].volume_confirmed is False


def test_high_confluence_with_fundamental_score_and_sqlite(tmp_path: Path) -> None:
    """Verify HIGH_CONFLUENCE tagging when Fundamental Score >= 70 and HTF is in uptrend."""
    db_path = tmp_path / "test_screener.db"
    conn = get_signals_connection(db_path)
    try:
        stock = StockConstituent("APL Apollo Tubes Ltd.", "Capital Goods", "APLAPOLLO", "INE702C01027")
        metrics = FundamentalMetrics(
            symbol="APLAPOLLO",
            roe=25.0,
            roce=28.0,
            operating_margin=16.0,
            net_margin=10.0,
            margin_consistency=0.9,
            revenue_growth=15.0,
            eps_growth=20.0,
            debt_to_equity=0.2,
            interest_coverage=10.0,
            free_cash_flow=1000.0,
            pe_ratio=25.0,
            peg_ratio=1.2,
            promoter_holding=50.0,
            institutional_holding=25.0,
        )
        score = score_fundamentals(metrics, nse_industry=stock.industry)
        upsert_stock_result(conn, stock, metrics, score)

        scores_map = get_fundamental_scores_map(conn)
        assert scores_map["APLAPOLLO"] >= 70.0

        engine = SignalEngine(volume_threshold=1.5, confluence_min_score=70.0)
        # Seed 1d higher timeframe in uptrend (SMA5 > SMA20)
        htf_closes = [100.0] * 15 + [105.0, 108.0, 110.0, 112.0, 115.0]
        engine.update_trend_state("APLAPOLLO", "1d", _make_candles(htf_closes))

        # Trigger fresh 5/20 bullish crossover on 5m
        ltf_closes = [100.0] * 20 + [110.0]
        ltf_vols = [1000.0] * 20 + [2000.0]
        events = engine.evaluate(
            "APLAPOLLO",
            "5m",
            _make_candles(ltf_closes, ltf_vols),
            fundamental_score=scores_map["APLAPOLLO"],
            mode="REPLAY",
        )
        assert len(events) == 1
        assert events[0].confluence_tag == "HIGH_CONFLUENCE"
        assert events[0].volume_confirmed is True

        insert_signal(conn, events[0])
        logged = get_recent_signals(conn, limit=10)
        assert len(logged) == 1
        assert logged[0]["symbol"] == "APLAPOLLO"
        assert logged[0]["confluence_tag"] == "HIGH_CONFLUENCE"
    finally:
        conn.close()


def test_fewer_than_200_candles_handled_gracefully() -> None:
    """Engine and buffer handle < 200 candles (and even < 20) without crashing."""
    engine = SignalEngine()
    assert engine.evaluate("NEWIPO", "1d", _make_candles([100.0] * 10)) == []

    # 50 candles: 5/20 can evaluate, 50/200 is skipped gracefully
    closes = [100.0] * 49 + [115.0]
    events = engine.evaluate("NEWIPO", "1d", _make_candles(closes))
    assert len(events) == 1
    assert events[0].signal_type == SIGNAL_BULLISH_5_20

    # Verify MultiTimeframeBuffer aggregates 5m into 15m/1h/1d cleanly
    buf = MultiTimeframeBuffer(maxlen=300)
    for c in _make_candles([100.0] * 6):
        buf.ingest_5m_candle("NEWIPO", c)
    assert len(buf.get_candles("NEWIPO", "5m")) == 6
    assert len(buf.get_candles("NEWIPO", "15m")) >= 1
