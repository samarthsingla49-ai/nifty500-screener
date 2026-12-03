"""FeedManager controller coordinating REPLAY, POLLING, and LIVE adapters."""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, time as dtime, timedelta, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from backend.api.ws import ConnectionManager
from backend.fundamentals.db import DEFAULT_DB_PATH
from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.feeds.base import BaseFeedAdapter, FeedMode, FeedStatus, is_nse_market_hours
from backend.market_data.feeds.replay_adapter import ReplayFeedAdapter
from backend.market_data.feeds.upstox_adapter import UpstoxLiveAdapter
from backend.market_data.feeds.yfinance_poller import YFinancePollerAdapter
from backend.signals.db import get_signals_connection, insert_signal
from backend.signals.engine import SignalEngine, SignalEvent

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))


def is_nse_market_hours(now: Optional[datetime] = None) -> bool:
    """Return True if current IST time is Mon-Fri between 09:15 and 15:30."""
    ist_now = (now or datetime.now(timezone.utc)).astimezone(IST)
    if ist_now.weekday() >= 5:
        return False
    current_t = ist_now.time()
    return dtime(9, 15) <= current_t <= dtime(15, 30)


class FeedManager:
    """Manages a single active feed adapter, signal persistence, and WS broadcasting."""

    def __init__(
        self,
        ws_manager: ConnectionManager,
        db_path: Optional[Path] = None,
        volume_threshold: float = 1.5,
        auto_start_adapter: bool = True,
    ) -> None:
        load_dotenv()
        self.ws_manager = ws_manager
        self.db_path = db_path or DEFAULT_DB_PATH
        self.auto_start_adapter = auto_start_adapter

        self.upstox_access_token = os.getenv("UPSTOX_ACCESS_TOKEN", "").strip()
        raw_mode = os.getenv("FEED_MODE", "REPLAY").strip().upper()
        try:
            self._requested_mode = FeedMode(raw_mode)
        except ValueError:
            logger.warning("Unknown FEED_MODE '%s' in .env; defaulting to REPLAY", raw_mode)
            self._requested_mode = FeedMode.REPLAY

        self.buffer = MultiTimeframeBuffer(maxlen=300)
        self.engine = SignalEngine(volume_threshold=volume_threshold)
        self._active_adapter: Optional[BaseFeedAdapter] = None
        self._active_mode: FeedMode = FeedMode.REPLAY
        self._fallback_reason: Optional[str] = None
        self._lock = asyncio.Lock()

    @property
    def upstox_configured(self) -> bool:
        return bool(self.upstox_access_token)

    @property
    def active_mode(self) -> FeedMode:
        return self._active_mode

    @property
    def fallback_reason(self) -> Optional[str]:
        return self._fallback_reason

    def _resolve_effective_mode(self, requested: FeedMode) -> FeedMode:
        self._fallback_reason = None
        if requested == FeedMode.LIVE and not self.upstox_configured:
            fallback = FeedMode.POLLING if is_nse_market_hours() else FeedMode.REPLAY
            msg = (
                f"FEED_MODE=LIVE requested, but UPSTOX_ACCESS_TOKEN is missing/empty. "
                f"Falling back automatically to {fallback.value}."
            )
            logger.warning(msg)
            self._fallback_reason = msg
            return fallback
        return requested

    def _build_adapter(
        self,
        mode: FeedMode,
        replay_speed: float = 25.0,
        stock_limit: int = 50,
    ) -> BaseFeedAdapter:
        if mode == FeedMode.REPLAY:
            return ReplayFeedAdapter(
                buffer=self.buffer,
                engine=self.engine,
                on_signal=self._handle_signal,
                db_path=self.db_path,
                stock_limit=stock_limit,
                replay_speed=replay_speed,
            )
        if mode == FeedMode.POLLING:
            return YFinancePollerAdapter(
                buffer=self.buffer,
                engine=self.engine,
                on_signal=self._handle_signal,
                db_path=self.db_path,
                stock_limit=stock_limit,
            )
        return UpstoxLiveAdapter(
            access_token=self.upstox_access_token,
            buffer=self.buffer,
            engine=self.engine,
            on_signal=self._handle_signal,
            db_path=self.db_path,
            stock_limit=stock_limit,
        )

    async def start(self) -> None:
        """Start the initial configured feed adapter."""
        await self.switch_mode(self._requested_mode, volume_threshold=self.engine.volume_threshold)

    async def stop(self) -> None:
        """Stop any running feed adapter."""
        async with self._lock:
            if self._active_adapter is not None:
                await self._active_adapter.stop()
                self._active_adapter = None

    async def switch_mode(
        self,
        requested_mode: FeedMode,
        volume_threshold: Optional[float] = None,
        replay_speed: float = 25.0,
        stock_limit: int = 50,
    ) -> FeedStatus:
        """Switch to a new feed mode, stopping any previous adapter first."""
        async with self._lock:
            if self._active_adapter is not None:
                await self._active_adapter.stop()
                self._active_adapter = None

            if volume_threshold is not None:
                self.engine.volume_threshold = volume_threshold

            effective_mode = self._resolve_effective_mode(requested_mode)
            self._active_mode = effective_mode
            self._active_adapter = self._build_adapter(
                effective_mode,
                replay_speed=replay_speed,
                stock_limit=stock_limit,
            )
            if self.auto_start_adapter:
                await self._active_adapter.start()

            return self.status()

    def status(self) -> FeedStatus:
        """Return current FeedManager status."""
        if self._active_adapter is not None:
            st = self._active_adapter.status()
            if self._fallback_reason and not st.error:
                st.error = self._fallback_reason
            return st
        return FeedStatus(
            mode=self._active_mode,
            running=False,
            tracked_stocks=0,
            last_tick_at=None,
            error=self._fallback_reason,
        )

    async def _handle_signal(self, event: SignalEvent) -> None:
        """Persist triggered signal to SQLite and broadcast over WebSocket."""
        conn = get_signals_connection(self.db_path)
        try:
            signal_id = insert_signal(conn, event)
        finally:
            conn.close()

        payload = {
            "type": "signal",
            "data": {
                "id": signal_id,
                "symbol": event.symbol,
                "timeframe": event.timeframe,
                "signal_type": event.signal_type,
                "trigger_price": event.trigger_price,
                "volume_ratio": event.volume_ratio,
                "volume_confirmed": event.volume_confirmed,
                "fundamental_score": event.fundamental_score,
                "confluence_tag": event.confluence_tag,
                "timestamp": event.timestamp.isoformat(),
                "mode": event.mode,
            },
        }
        await self.ws_manager.broadcast_json(payload)
