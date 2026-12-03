"""Base interface and status models for pluggable market data feeds."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, time as dtime, timedelta, timezone
from enum import Enum
from typing import Awaitable, Callable, Optional

from backend.signals.engine import SignalEvent

IST = timezone(timedelta(hours=5, minutes=30))


def is_nse_market_hours(now: Optional[datetime] = None) -> bool:
    """Return True if current IST time is Mon-Fri between 09:15 and 15:30."""
    ist_now = (now or datetime.now(timezone.utc)).astimezone(IST)
    if ist_now.weekday() >= 5:
        return False
    current_t = ist_now.time()
    return dtime(9, 15) <= current_t <= dtime(15, 30)


class FeedMode(str, Enum):
    """Supported feed execution modes."""

    REPLAY = "REPLAY"
    POLLING = "POLLING"
    LIVE = "LIVE"


SignalCallback = Callable[[SignalEvent], Awaitable[None]]


@dataclass
class FeedStatus:
    """Current operational status of a feed adapter."""

    mode: FeedMode
    running: bool
    tracked_stocks: int = 0
    last_tick_at: Optional[datetime] = None
    error: Optional[str] = None
    status_message: Optional[str] = None


class BaseFeedAdapter(ABC):
    """Abstract base class for REPLAY, POLLING, and LIVE feed adapters."""

    mode: FeedMode

    @abstractmethod
    async def start(self) -> None:
        """Start streaming or polling market data."""

    @abstractmethod
    async def stop(self) -> None:
        """Gracefully stop the adapter and release resources."""

    @abstractmethod
    def status(self) -> FeedStatus:
        """Return current adapter status."""
