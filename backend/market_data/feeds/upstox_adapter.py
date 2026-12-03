"""Adapter C: Upstox API V3 WebSocket & Historical Warm-Up Adapter."""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
import threading
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.feeds.base import (
    BaseFeedAdapter,
    FeedMode,
    FeedStatus,
    SignalCallback,
    is_nse_market_hours,
)
from backend.market_data.models import Candle
from backend.signals.db import get_fundamental_scores_map, get_signals_connection
from backend.signals.engine import SignalEngine

logger = logging.getLogger(__name__)

UPSTOX_V3_HISTORICAL_URL = "https://api.upstox.com/v3/historical-candle"
UPSTOX_V3_INTRADAY_URL = "https://api.upstox.com/v3/historical-candle/intraday"

# Upstox V3 unit/interval mapping for supported timeframes
UPSTOX_TIMEFRAME_PARAMS: Dict[str, Tuple[str, str, int, int]] = {
    # timeframe: (unit, interval, total_lookback_days, max_chunk_days)
    # 5m & 15m use <= 28-day chunks to stay safely within Upstox's 30-day intraday window limit
    "5m": ("minutes", "5", 56, 28),
    "15m": ("minutes", "15", 84, 28),
    "1h": ("hours", "1", 210, 90),
    "1d": ("days", "1", 400, 400),
}


def load_upstox_access_token() -> str:
    """Load UPSTOX_ACCESS_TOKEN from .env without ever logging or printing its value."""
    load_dotenv()
    return os.getenv("UPSTOX_ACCESS_TOKEN", "").strip()


def isin_to_upstox_key(isin: str) -> str:
    """Convert an NSE ISIN into an Upstox V3 instrument key (NSE_EQ|<ISIN>)."""
    cleaned = isin.strip().upper()
    if not cleaned:
        raise ValueError("ISIN cannot be empty")
    return f"NSE_EQ|{cleaned}"


def encode_instrument_key(instrument_key: str) -> str:
    """URL-encode an Upstox instrument key (e.g. NSE_EQ|INE... -> NSE_EQ%7CINE...)."""
    return quote(instrument_key, safe="")


def build_date_chunks(
    end_date: date,
    total_days: int,
    max_chunk_days: int = 28,
) -> List[Tuple[str, str]]:
    """Split [end_date - total_days, end_date] into <= max_chunk_days (from_date, to_date) pairs."""
    if max_chunk_days < 1:
        raise ValueError("max_chunk_days must be >= 1")
    chunks: List[Tuple[str, str]] = []
    start_bound = end_date - timedelta(days=total_days)
    cursor_to = end_date

    while cursor_to > start_bound:
        cursor_from = max(start_bound, cursor_to - timedelta(days=max_chunk_days))
        chunks.append((cursor_from.isoformat(), cursor_to.isoformat()))
        cursor_to = cursor_from - timedelta(days=1)

    chunks.reverse()
    return chunks


def build_isin_key_map(conn: sqlite3.Connection, limit: Optional[int] = None) -> Dict[str, str]:
    """Build {symbol: 'NSE_EQ|<ISIN>'} map from screener.db stocks table."""
    query = """
        SELECT s.symbol, s.isin
        FROM stocks s
        LEFT JOIN fundamental_scores sc ON sc.symbol = s.symbol
        WHERE s.isin IS NOT NULL AND TRIM(s.isin) != ''
        ORDER BY COALESCE(sc.total_score, 0) DESC, s.symbol ASC
    """
    rows = conn.execute(f"{query} LIMIT ?" if limit else query, (limit,) if limit else ()).fetchall()
    return {str(row["symbol"]).upper(): isin_to_upstox_key(str(row["isin"])) for row in rows}


def _get_attr_or_key(obj: Any, key: str) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def extract_upstox_ltpc(payload: Any, instrument_key: str) -> Optional[Tuple[float, float, datetime]]:
    """Extract (ltp, volume, timestamp) from Upstox V3 MarketDataStreamerV3 fullFeed payload."""
    feeds = _get_attr_or_key(payload, "feeds")
    if not feeds:
        return None
    feed_entry = feeds.get(instrument_key) if isinstance(feeds, dict) else _get_attr_or_key(feeds, instrument_key)
    if not feed_entry:
        return None

    full_feed = _get_attr_or_key(feed_entry, "fullFeed")
    market_ff = _get_attr_or_key(full_feed, "marketFF")
    ltpc = _get_attr_or_key(market_ff, "ltpc")
    if not ltpc:
        return None

    ltp = _get_attr_or_key(ltpc, "ltp")
    if ltp is None:
        return None

    vtt = _get_attr_or_key(market_ff, "vtt")
    volume = float(vtt) if vtt is not None else 0.0

    ltt = _get_attr_or_key(ltpc, "ltt")
    if ltt is not None:
        try:
            ts = datetime.fromtimestamp(float(ltt) / 1000.0, tz=timezone.utc)
        except (TypeError, ValueError):
            ts = datetime.now(timezone.utc)
    else:
        ts = datetime.now(timezone.utc)

    return float(ltp), volume, ts


def _parse_upstox_candle_rows(raw_candles: List[Any]) -> List[Candle]:
    """Parse raw Upstox V3 candle arrays into clean, ascending Candle objects."""
    candles: List[Candle] = []
    for row in raw_candles:
        if not isinstance(row, (list, tuple)) or len(row) < 6:
            continue
        try:
            ts = datetime.fromisoformat(str(row[0]))
            o, h, l, c, v = float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5])
        except (TypeError, ValueError):
            continue
        if o <= 0 or h <= 0 or l <= 0 or c <= 0:
            continue
        candles.append(Candle(timestamp=ts, open=o, high=h, low=l, close=c, volume=max(0.0, v)))
    candles.sort(key=lambda bar: bar.timestamp)
    return candles


async def _upstox_get_json(
    client: httpx.AsyncClient,
    url: str,
    access_token: str,
    rate_limit_delay: float = 0.12,
    max_retries: int = 2,
) -> Dict[str, Any]:
    """Execute a rate-limited Upstox V3 GET request with 429 retry backoff."""
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    for attempt in range(max_retries + 1):
        resp = await client.get(url, headers=headers)
        if resp.status_code == 429 and attempt < max_retries:
            retry_after = float(resp.headers.get("Retry-After", 1.5 * (attempt + 1)))
            logger.warning("Upstox rate limit (429); backing off for %.1fs", retry_after)
            await asyncio.sleep(retry_after)
            continue
        resp.raise_for_status()
        if rate_limit_delay > 0:
            await asyncio.sleep(rate_limit_delay)
        return resp.json()
    return {}


async def fetch_upstox_v3_historical_candles(
    access_token: str,
    instrument_key: str,
    unit: str,
    interval: str,
    to_date: str,
    from_date: str,
    rate_limit_delay: float = 0.12,
    client: Optional[httpx.AsyncClient] = None,
) -> List[Candle]:
    """Fetch historical candles from Upstox V3 API safely under rate limits."""
    encoded_key = encode_instrument_key(instrument_key)
    url = f"{UPSTOX_V3_HISTORICAL_URL}/{encoded_key}/{unit}/{interval}/{to_date}/{from_date}"

    if client is not None:
        data = await _upstox_get_json(client, url, access_token, rate_limit_delay=rate_limit_delay)
    else:
        async with httpx.AsyncClient(timeout=15.0) as owned_client:
            data = await _upstox_get_json(owned_client, url, access_token, rate_limit_delay=rate_limit_delay)

    return _parse_upstox_candle_rows(data.get("data", {}).get("candles", []))


async def fetch_upstox_v3_intraday_candles(
    access_token: str,
    instrument_key: str,
    unit: str,
    interval: str,
    rate_limit_delay: float = 0.12,
    client: Optional[httpx.AsyncClient] = None,
) -> List[Candle]:
    """Fetch today's intraday candles from Upstox V3 intraday endpoint."""
    encoded_key = encode_instrument_key(instrument_key)
    url = f"{UPSTOX_V3_INTRADAY_URL}/{encoded_key}/{unit}/{interval}"

    if client is not None:
        data = await _upstox_get_json(client, url, access_token, rate_limit_delay=rate_limit_delay)
    else:
        async with httpx.AsyncClient(timeout=15.0) as owned_client:
            data = await _upstox_get_json(owned_client, url, access_token, rate_limit_delay=rate_limit_delay)

    return _parse_upstox_candle_rows(data.get("data", {}).get("candles", []))


async def fetch_upstox_timeframe_candles(
    access_token: str,
    instrument_key: str,
    timeframe: str,
    rate_limit_delay: float = 0.12,
    include_intraday: bool = True,
) -> List[Candle]:
    """Fetch 200+ historical + intraday candles for a timeframe using <=28-day chunks."""
    if timeframe not in UPSTOX_TIMEFRAME_PARAMS:
        raise ValueError(f"Unsupported timeframe '{timeframe}'")

    unit, interval, total_days, max_chunk_days = UPSTOX_TIMEFRAME_PARAMS[timeframe]
    chunks = build_date_chunks(date.today(), total_days=total_days, max_chunk_days=max_chunk_days)

    merged: Dict[datetime, Candle] = {}
    async with httpx.AsyncClient(timeout=15.0) as client:
        for from_str, to_str in chunks:
            try:
                bars = await fetch_upstox_v3_historical_candles(
                    access_token=access_token,
                    instrument_key=instrument_key,
                    unit=unit,
                    interval=interval,
                    to_date=to_str,
                    from_date=from_str,
                    rate_limit_delay=rate_limit_delay,
                    client=client,
                )
                for b in bars:
                    merged[b.timestamp] = b
            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "Upstox historical chunk %s..%s failed for %s (%s): HTTP %s",
                    from_str,
                    to_str,
                    instrument_key,
                    timeframe,
                    exc.response.status_code,
                )

        if include_intraday and timeframe in ("5m", "15m", "1h"):
            try:
                intraday_bars = await fetch_upstox_v3_intraday_candles(
                    access_token=access_token,
                    instrument_key=instrument_key,
                    unit=unit,
                    interval=interval,
                    rate_limit_delay=rate_limit_delay,
                    client=client,
                )
                for b in intraday_bars:
                    merged[b.timestamp] = b
            except httpx.HTTPStatusError as exc:
                logger.debug(
                    "Upstox intraday fetch skipped for %s (%s): HTTP %s",
                    instrument_key,
                    timeframe,
                    exc.response.status_code,
                )

    return [merged[ts] for ts in sorted(merged.keys())]


class UpstoxLiveAdapter(BaseFeedAdapter):
    """Live feed adapter using Upstox MarketDataStreamerV3 in 'full' mode."""

    mode = FeedMode.LIVE

    def __init__(
        self,
        access_token: Optional[str],
        buffer: MultiTimeframeBuffer,
        engine: SignalEngine,
        on_signal: SignalCallback,
        db_path: Optional[Path] = None,
        stock_limit: int = 50,
    ) -> None:
        self.access_token = (access_token or "").strip() or load_upstox_access_token()
        self.buffer = buffer
        self.engine = engine
        self.on_signal = on_signal
        self.db_path = db_path
        self.stock_limit = stock_limit

        self._running = False
        self._connected = False
        self._market_info_received = False
        self._tracked_stocks = 0
        self._last_tick_at: Optional[datetime] = None
        self._error: Optional[str] = None
        self._status_message: Optional[str] = None
        self._streamer: Any = None
        self._connect_thread: Optional[threading.Thread] = None
        self._warmup_task: Optional[asyncio.Task] = None
        self._warmup_done = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._key_to_symbol: Dict[str, str] = {}
        self._scores_map: Dict[str, float] = {}
        # Tracks in-progress 5m bar: symbol -> (Candle, start_vtt)
        self._active_5m: Dict[str, Tuple[Candle, float]] = {}

    def _refresh_status_message(self) -> None:
        if not self._connected:
            self._status_message = "Connecting to Upstox..."
        elif is_nse_market_hours():
            self._status_message = "Connected to Upstox — Live"
        else:
            self._status_message = "Connected to Upstox — Market Closed"

    async def start(self) -> None:
        if self._running:
            return
        if not self.access_token:
            raise ValueError("UPSTOX_ACCESS_TOKEN is required for UpstoxLiveAdapter")

        import upstox_client

        self._loop = asyncio.get_running_loop()
        conn = get_signals_connection(self.db_path)
        try:
            self._scores_map = get_fundamental_scores_map(conn, limit=self.stock_limit)
            sym_to_key = build_isin_key_map(conn, limit=self.stock_limit)
        finally:
            conn.close()

        self._key_to_symbol = {v: k for k, v in sym_to_key.items()}
        instrument_keys = list(sym_to_key.values())
        self._tracked_stocks = len(instrument_keys)

        config = upstox_client.Configuration()
        config.access_token = self.access_token
        api_client = upstox_client.ApiClient(config)

        self._streamer = upstox_client.MarketDataStreamerV3(api_client, instrument_keys, "full")
        self._streamer.auto_reconnect(True, 10, 5)
        self._streamer.on("open", self._handle_sdk_open)
        self._streamer.on("close", self._handle_sdk_close)
        self._streamer.on("message", self._handle_sdk_message)
        self._streamer.on("error", self._handle_sdk_error)

        self._running = True
        self._error = None
        self._refresh_status_message()

        # Run SDK connect() in a daemon thread so it never blocks the FastAPI event loop
        self._connect_thread = threading.Thread(target=self._streamer.connect, daemon=True)
        self._connect_thread.start()

        # Warm up 200+ historical candles for all tracked stocks in background
        self._warmup_task = asyncio.create_task(self._warmup_historical())

    async def _warmup_historical(self) -> None:
        """Seed 5m/15m/1h/1d buffers with 200+ Upstox historical candles per stock."""
        items = list(self._key_to_symbol.items())
        total = len(items)
        for idx, (inst_key, sym) in enumerate(items, start=1):
            if not self._running:
                return
            self._status_message = f"Warming up Upstox history ({idx}/{total})..."
            for tf in ("1d", "1h", "15m", "5m"):
                if not self._running:
                    return
                try:
                    candles = await fetch_upstox_timeframe_candles(
                        access_token=self.access_token,
                        instrument_key=inst_key,
                        timeframe=tf,
                        rate_limit_delay=0.12,
                        include_intraday=True,
                    )
                    if candles:
                        self.buffer.seed(sym, tf, candles)
                        self.engine.update_trend_state(sym, tf, self.buffer.get_candles(sym, tf))
                except Exception as exc:
                    logger.warning("Upstox warm-up failed for %s (%s): %s", sym, tf, exc)
        self._warmup_done = True
        self._refresh_status_message()
        logger.info("Upstox historical warm-up complete for %d stocks.", total)

    async def stop(self) -> None:
        self._running = False
        self._connected = False
        if self._warmup_task is not None:
            self._warmup_task.cancel()
            try:
                await self._warmup_task
            except asyncio.CancelledError:
                pass
            self._warmup_task = None
        if self._streamer is not None:
            try:
                await asyncio.to_thread(self._streamer.disconnect)
            except Exception as exc:
                logger.warning("Error disconnecting Upstox streamer: %s", exc)
            self._streamer = None
        self._status_message = None

    def status(self) -> FeedStatus:
        if self._running and self._connected:
            self._refresh_status_message()
        return FeedStatus(
            mode=self.mode,
            running=self._running,
            tracked_stocks=self._tracked_stocks,
            last_tick_at=self._last_tick_at,
            error=self._error,
            status_message=self._status_message,
        )

    def _handle_sdk_open(self, *args: Any) -> None:
        self._connected = True
        self._error = None
        self._refresh_status_message()
        logger.info("%s", self._status_message)

    def _handle_sdk_close(self, *args: Any) -> None:
        self._connected = False
        if self._running:
            self._status_message = "Reconnecting to Upstox..."

    def _handle_sdk_error(self, error: Any) -> None:
        logger.error("Upstox MarketDataStreamerV3 error: %s", error)
        self._error = str(error)

    def _handle_sdk_message(self, payload: Any) -> None:
        if not self._running or self._loop is None:
            return
        self._connected = True
        msg_type = _get_attr_or_key(payload, "type")
        if msg_type == "market_info" or _get_attr_or_key(payload, "marketInfo") is not None:
            self._market_info_received = True
            self._refresh_status_message()
            return

        self._last_tick_at = datetime.now(timezone.utc)
        self._refresh_status_message()

        for inst_key, sym in self._key_to_symbol.items():
            extracted = extract_upstox_ltpc(payload, inst_key)
            if not extracted:
                continue
            ltp, vtt, ts = extracted
            minute = (ts.minute // 5) * 5
            bar_ts = ts.replace(minute=minute, second=0, microsecond=0)

            active = self._active_5m.get(sym)
            if active is None:
                bar = Candle(timestamp=bar_ts, open=ltp, high=ltp, low=ltp, close=ltp, volume=0.0)
                self._active_5m[sym] = (bar, vtt)
                continue

            prev_bar, start_vtt = active
            if bar_ts == prev_bar.timestamp:
                bar_vol = max(0.0, vtt - start_vtt) if vtt >= start_vtt else prev_bar.volume
                updated = Candle(
                    timestamp=prev_bar.timestamp,
                    open=prev_bar.open,
                    high=max(prev_bar.high, ltp),
                    low=min(prev_bar.low, ltp),
                    close=ltp,
                    volume=bar_vol,
                )
                self._active_5m[sym] = (updated, start_vtt)
            elif bar_ts > prev_bar.timestamp:
                # 5m bar just closed: flush completed bar into buffer and evaluate signals
                new_bar = Candle(timestamp=bar_ts, open=ltp, high=ltp, low=ltp, close=ltp, volume=0.0)
                self._active_5m[sym] = (new_bar, vtt)

                closed_events = self.buffer.ingest_5m_candle(sym, prev_bar)
                for tf, _ in closed_events:
                    events = self.engine.evaluate(
                        symbol=sym,
                        timeframe=tf,
                        candles=self.buffer.get_candles(sym, tf),
                        fundamental_score=self._scores_map.get(sym),
                        mode=self.mode.value,
                    )
                    for ev in events:
                        asyncio.run_coroutine_threadsafe(self.on_signal(ev), self._loop)
