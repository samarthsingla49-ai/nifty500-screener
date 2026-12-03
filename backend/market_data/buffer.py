"""In-memory multi-timeframe rolling candle buffer and 5m-to-HTF aggregator."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta
from typing import Deque, Dict, List, Optional, Tuple

from backend.market_data.models import TIMEFRAMES, Candle


def _bucket_start(ts: datetime, timeframe: str) -> datetime:
    """Return the period start timestamp for a given timeframe."""
    if timeframe == "5m":
        minute = (ts.minute // 5) * 5
        return ts.replace(minute=minute, second=0, microsecond=0)
    if timeframe == "15m":
        minute = (ts.minute // 15) * 15
        return ts.replace(minute=minute, second=0, microsecond=0)
    if timeframe == "1h":
        return ts.replace(minute=0, second=0, microsecond=0)
    if timeframe == "1d":
        return ts.replace(hour=0, minute=0, second=0, microsecond=0)
    raise ValueError(f"Unsupported timeframe: {timeframe}")


class MultiTimeframeBuffer:
    """Maintains rolling OHLCV buffers (maxlen=300) keyed by (symbol, timeframe)."""

    def __init__(self, maxlen: int = 300) -> None:
        self.maxlen = maxlen
        self._buffers: Dict[Tuple[str, str], Deque[Candle]] = {}
        # Tracks active in-progress aggregated candle per (symbol, timeframe) for 15m/1h/1d
        self._active_agg: Dict[Tuple[str, str], Candle] = {}

    def _get_deque(self, symbol: str, timeframe: str) -> Deque[Candle]:
        key = (symbol.upper(), timeframe)
        if key not in self._buffers:
            self._buffers[key] = deque(maxlen=self.maxlen)
        return self._buffers[key]

    def get_candles(self, symbol: str, timeframe: str) -> List[Candle]:
        """Return buffered candles in strictly ascending timestamp order."""
        return list(self._get_deque(symbol, timeframe))

    def seed(self, symbol: str, timeframe: str, candles: List[Candle]) -> None:
        """Seed buffer with historical candles, sorted strictly ascending and deduplicated."""
        if timeframe not in TIMEFRAMES:
            raise ValueError(f"Unsupported timeframe: {timeframe}")

        dedup: Dict[datetime, Candle] = {}
        for c in candles:
            if c.close <= 0 or c.open <= 0 or c.high <= 0 or c.low <= 0:
                continue
            dedup[c.timestamp] = c

        sorted_candles = [dedup[ts] for ts in sorted(dedup.keys())]
        dq = self._get_deque(symbol, timeframe)
        dq.clear()
        for c in sorted_candles[-self.maxlen :]:
            dq.append(c)

        if timeframe in ("15m", "1h", "1d") and dq:
            self._active_agg[(symbol.upper(), timeframe)] = dq[-1]

    def append_candle(self, symbol: str, timeframe: str, candle: Candle) -> None:
        """Append a candle or update the latest candle if timestamps match."""
        if candle.close <= 0:
            return
        dq = self._get_deque(symbol, timeframe)
        if dq:
            last = dq[-1]
            if candle.timestamp == last.timestamp:
                dq[-1] = candle
                return
            if candle.timestamp < last.timestamp:
                return
        dq.append(candle)

    def ingest_5m_candle(self, symbol: str, candle_5m: Candle) -> List[Tuple[str, Candle]]:
        """Ingest a closed 5m candle and update 5m, 15m, 1h, and 1d buffers.

        Returns a list of (timeframe, closed_candle) events. A higher-timeframe
        candle is emitted as closed when its time bucket advances to a new period.
        """
        sym = symbol.upper()
        if candle_5m.close <= 0:
            return []

        closed_events: List[Tuple[str, Candle]] = []

        # 5m candle is already closed upon arrival
        self.append_candle(sym, "5m", candle_5m)
        closed_events.append(("5m", candle_5m))

        for htf in ("15m", "1h", "1d"):
            bucket_ts = _bucket_start(candle_5m.timestamp, htf)
            key = (sym, htf)
            active = self._active_agg.get(key)

            if active is None:
                new_bar = Candle(
                    timestamp=bucket_ts,
                    open=candle_5m.open,
                    high=candle_5m.high,
                    low=candle_5m.low,
                    close=candle_5m.close,
                    volume=candle_5m.volume,
                )
                self._active_agg[key] = new_bar
                self.append_candle(sym, htf, new_bar)
            elif bucket_ts == _bucket_start(active.timestamp, htf):
                # Same period: update OHLCV in place
                updated_bar = Candle(
                    timestamp=active.timestamp,
                    open=active.open,
                    high=max(active.high, candle_5m.high),
                    low=min(active.low, candle_5m.low),
                    close=candle_5m.close,
                    volume=active.volume + candle_5m.volume,
                )
                self._active_agg[key] = updated_bar
                self.append_candle(sym, htf, updated_bar)
            elif bucket_ts > _bucket_start(active.timestamp, htf):
                # Previous HTF bar just closed; emit closed event for the completed bar
                closed_events.append((htf, active))
                new_bar = Candle(
                    timestamp=bucket_ts,
                    open=candle_5m.open,
                    high=candle_5m.high,
                    low=candle_5m.low,
                    close=candle_5m.close,
                    volume=candle_5m.volume,
                )
                self._active_agg[key] = new_bar
                self.append_candle(sym, htf, new_bar)

        return closed_events
