"""Adapter B: Chunked 5-minute yfinance batch poller."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import yfinance as yf

from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.feeds.base import BaseFeedAdapter, FeedMode, FeedStatus, SignalCallback
from backend.market_data.loader import dataframe_to_candles, fetch_ohlcv_history
from backend.market_data.models import Candle
from backend.signals.db import get_fundamental_scores_map, get_signals_connection
from backend.signals.engine import SignalEngine

logger = logging.getLogger(__name__)


def parse_chunked_download_df(df: pd.DataFrame, yf_symbols: List[str]) -> Dict[str, List[Candle]]:
    """Parse yf.download(..., group_by='ticker') output into {bare_symbol: [Candle, ...]}."""
    result: Dict[str, List[Candle]] = {}
    if df is None or df.empty:
        return result

    if isinstance(df.columns, pd.MultiIndex):
        level0 = set(df.columns.get_level_values(0))
        level1 = set(df.columns.get_level_values(1))
        for yf_sym in yf_symbols:
            bare = yf_sym.replace(".NS", "").upper()
            if yf_sym in level0:
                sub_df = df[yf_sym].dropna(how="all")
            elif yf_sym in level1:
                sub_df = df.xs(yf_sym, axis=1, level=1).dropna(how="all")
            else:
                continue
            candles = dataframe_to_candles(sub_df)
            if candles:
                result[bare] = candles
    elif len(yf_symbols) == 1:
        bare = yf_symbols[0].replace(".NS", "").upper()
        candles = dataframe_to_candles(df)
        if candles:
            result[bare] = candles

    return result


def seconds_until_next_5m_close(now: Optional[datetime] = None) -> float:
    """Return seconds remaining until the next 5-minute boundary (+2s buffer)."""
    current = now or datetime.now(timezone.utc)
    minute_block = ((current.minute // 5) + 1) * 5
    next_boundary = current.replace(second=2, microsecond=0) + timedelta(minutes=(minute_block - current.minute))
    return max(1.0, (next_boundary - current).total_seconds())


class YFinancePollerAdapter(BaseFeedAdapter):
    """Polls Yahoo Finance in safe 25-50 ticker chunks every 5 minutes."""

    mode = FeedMode.POLLING

    def __init__(
        self,
        buffer: MultiTimeframeBuffer,
        engine: SignalEngine,
        on_signal: SignalCallback,
        db_path: Optional[Path] = None,
        stock_limit: int = 50,
        chunk_size: int = 30,
        chunk_delay: float = 1.0,
        poll_interval_seconds: Optional[float] = 300.0,
    ) -> None:
        self.buffer = buffer
        self.engine = engine
        self.on_signal = on_signal
        self.db_path = db_path
        self.stock_limit = stock_limit
        self.chunk_size = max(1, min(50, chunk_size))
        self.chunk_delay = chunk_delay
        self.poll_interval_seconds = poll_interval_seconds

        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._tracked_stocks = 0
        self._last_tick_at: Optional[datetime] = None
        self._error: Optional[str] = None
        self._scores_map: Dict[str, float] = {}

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._error = None
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def status(self) -> FeedStatus:
        return FeedStatus(
            mode=self.mode,
            running=self._running,
            tracked_stocks=self._tracked_stocks,
            last_tick_at=self._last_tick_at,
            error=self._error,
        )

    async def poll_once(self, symbols: List[str]) -> int:
        """Run a single chunked poll cycle across the provided NSE symbols."""
        yf_tickers = [f"{s}.NS" for s in symbols]
        signals_fired = 0

        for i in range(0, len(yf_tickers), self.chunk_size):
            if not self._running:
                break
            chunk = yf_tickers[i : i + self.chunk_size]
            try:
                df = await asyncio.to_thread(
                    yf.download,
                    tickers=chunk,
                    interval="5m",
                    period="1d",
                    group_by="ticker",
                    threads=True,
                    progress=False,
                    auto_adjust=False,
                )
                parsed = parse_chunked_download_df(df, chunk)
                self._last_tick_at = datetime.now(timezone.utc)

                for sym, candles in parsed.items():
                    existing = self.buffer.get_candles(sym, "5m")
                    last_ts = existing[-1].timestamp if existing else None
                    new_candles = [c for c in candles if last_ts is None or c.timestamp > last_ts]
                    for c in new_candles:
                        closed_events = self.buffer.ingest_5m_candle(sym, c)
                        for tf, _ in closed_events:
                            events = self.engine.evaluate(
                                symbol=sym,
                                timeframe=tf,
                                candles=self.buffer.get_candles(sym, tf),
                                fundamental_score=self._scores_map.get(sym),
                                mode=self.mode.value,
                            )
                            for ev in events:
                                signals_fired += 1
                                await self.on_signal(ev)
            except Exception as exc:
                logger.warning("YFinancePollerAdapter chunk error: %s", exc)
                self._error = str(exc)

            if i + self.chunk_size < len(yf_tickers) and self.chunk_delay > 0:
                await asyncio.sleep(self.chunk_delay)

        return signals_fired

    async def _run_loop(self) -> None:
        try:
            conn = get_signals_connection(self.db_path)
            try:
                self._scores_map = get_fundamental_scores_map(conn, limit=self.stock_limit)
            finally:
                conn.close()

            symbols = list(self._scores_map.keys())
            self._tracked_stocks = len(symbols)
            if not symbols:
                logger.warning("YFinancePollerAdapter: no stocks found in screener.db")
                self._running = False
                return

            # Warm up 1d and 1h trend states
            for sym in symbols:
                if not self._running:
                    return
                for tf in ("5m", "15m", "1h", "1d"):
                    if not self.buffer.get_candles(sym, tf):
                        candles = await asyncio.to_thread(fetch_ohlcv_history, sym, tf)
                        self.buffer.seed(sym, tf, candles)
                        self.engine.update_trend_state(sym, tf, self.buffer.get_candles(sym, tf))

            while self._running:
                await self.poll_once(symbols)
                if not self._running:
                    break
                wait_s = (
                    self.poll_interval_seconds
                    if self.poll_interval_seconds is not None and self.poll_interval_seconds < 300.0
                    else seconds_until_next_5m_close()
                )
                await asyncio.sleep(wait_s)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("YFinancePollerAdapter fatal error: %s", exc)
            self._error = str(exc)
        finally:
            self._running = False
