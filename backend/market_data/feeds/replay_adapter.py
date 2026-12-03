"""Adapter A: Asynchronous wrapper around Part 2's Market Replay Simulator."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.feeds.base import BaseFeedAdapter, FeedMode, FeedStatus, SignalCallback
from backend.market_data.loader import fetch_ohlcv_history
from backend.market_data.models import Candle
from backend.signals.db import get_fundamental_scores_map, get_signals_connection
from backend.signals.engine import SignalEngine

logger = logging.getLogger(__name__)


class ReplayFeedAdapter(BaseFeedAdapter):
    """Streams historical 5m candles chronologically at configurable speed."""

    mode = FeedMode.REPLAY

    def __init__(
        self,
        buffer: MultiTimeframeBuffer,
        engine: SignalEngine,
        on_signal: SignalCallback,
        db_path: Optional[Path] = None,
        stock_limit: int = 10,
        replay_speed: float = 25.0,
        replay_bars: int = 120,
    ) -> None:
        self.buffer = buffer
        self.engine = engine
        self.on_signal = on_signal
        self.db_path = db_path
        self.stock_limit = stock_limit
        self.replay_speed = replay_speed
        self.replay_bars = replay_bars

        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._tracked_stocks = 0
        self._last_tick_at: Optional[datetime] = None
        self._error: Optional[str] = None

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

    async def _run_loop(self) -> None:
        try:
            conn = get_signals_connection(self.db_path)
            try:
                scores_map = get_fundamental_scores_map(conn, limit=self.stock_limit)
            finally:
                conn.close()

            symbols = list(scores_map.keys())
            self._tracked_stocks = len(symbols)
            if not symbols:
                logger.warning("ReplayFeedAdapter: no stocks found in screener.db")
                self._running = False
                return

            replay_stream: List[Tuple[datetime, str, Candle]] = []
            for sym in symbols:
                if not self._running:
                    return
                candles_5m = await asyncio.to_thread(fetch_ohlcv_history, sym, "5m")
                if not candles_5m:
                    continue

                if len(candles_5m) > self.replay_bars:
                    warmup_5m = candles_5m[:-self.replay_bars]
                    stream_5m = candles_5m[-self.replay_bars:]
                else:
                    warmup_5m = []
                    stream_5m = candles_5m

                replay_start = stream_5m[0].timestamp
                self.buffer.seed(sym, "5m", warmup_5m)

                for htf in ("15m", "1h", "1d"):
                    htf_candles = await asyncio.to_thread(fetch_ohlcv_history, sym, htf)
                    prior_htf = [c for c in htf_candles if c.timestamp < replay_start]
                    self.buffer.seed(sym, htf, prior_htf)
                    self.engine.update_trend_state(sym, htf, self.buffer.get_candles(sym, htf))

                self.engine.update_trend_state(sym, "5m", self.buffer.get_candles(sym, "5m"))
                for c in stream_5m:
                    replay_stream.append((c.timestamp, sym, c))

            replay_stream.sort(key=lambda item: (item[0], item[1]))
            sleep_s = (1.0 / self.replay_speed) if self.replay_speed > 0 else 0.0

            for _, sym, candle_5m in replay_stream:
                if not self._running:
                    break
                self._last_tick_at = datetime.now(timezone.utc)
                closed_events = self.buffer.ingest_5m_candle(sym, candle_5m)
                for tf, _ in closed_events:
                    signals = self.engine.evaluate(
                        symbol=sym,
                        timeframe=tf,
                        candles=self.buffer.get_candles(sym, tf),
                        fundamental_score=scores_map.get(sym),
                        mode=self.mode.value,
                    )
                    for sig in signals:
                        await self.on_signal(sig)

                if sleep_s > 0:
                    await asyncio.sleep(sleep_s)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("ReplayFeedAdapter error: %s", exc)
            self._error = str(exc)
        finally:
            self._running = False
