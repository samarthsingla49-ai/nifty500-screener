"""Shared OHLCV candle model and timeframe configuration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Tuple

TIMEFRAMES: Tuple[str, ...] = ("5m", "15m", "1h", "1d")

LOOKBACK_PERIODS: Dict[str, str] = {
    "5m": "60d",
    "15m": "60d",
    "1h": "1y",
    "1d": "2y",
}


@dataclass(frozen=True)
class Candle:
    """Represents a single OHLCV bar."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
