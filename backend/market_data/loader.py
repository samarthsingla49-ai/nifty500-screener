"""Historical OHLCV warm-up loader using yfinance."""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime
from typing import Dict, Iterable, List, Optional

import pandas as pd
import yfinance as yf

from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.models import LOOKBACK_PERIODS, TIMEFRAMES, Candle

logger = logging.getLogger(__name__)


def _to_valid_float(val: object) -> Optional[float]:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def dataframe_to_candles(df: pd.DataFrame) -> List[Candle]:
    """Convert a yfinance OHLCV DataFrame into sorted, clean Candle objects."""
    if df is None or df.empty:
        return []

    # Flatten MultiIndex columns if present
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]

    candles: List[Candle] = []
    for idx, row in df.iterrows():
        o = _to_valid_float(row.get("Open"))
        h = _to_valid_float(row.get("High"))
        l = _to_valid_float(row.get("Low"))
        c = _to_valid_float(row.get("Close"))
        v = _to_valid_float(row.get("Volume"))

        if o is None or h is None or l is None or c is None:
            continue
        if o <= 0 or h <= 0 or l <= 0 or c <= 0:
            continue

        vol = max(0.0, v) if v is not None else 0.0
        ts = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else idx
        if not isinstance(ts, datetime):
            continue

        candles.append(
            Candle(
                timestamp=ts,
                open=o,
                high=h,
                low=l,
                close=c,
                volume=vol,
            )
        )

    candles.sort(key=lambda bar: bar.timestamp)
    return candles


def fetch_ohlcv_history(
    symbol: str,
    timeframe: str,
    period: Optional[str] = None,
    max_retries: int = 2,
    retry_backoff: float = 1.5,
) -> List[Candle]:
    """Fetch historical OHLCV candles for a single NSE symbol and timeframe."""
    if timeframe not in LOOKBACK_PERIODS:
        raise ValueError(f"Unsupported timeframe '{timeframe}'. Expected one of {TIMEFRAMES}.")

    resolved_period = period or LOOKBACK_PERIODS[timeframe]
    yf_symbol = f"{symbol.upper()}.NS"

    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            ticker = yf.Ticker(yf_symbol)
            df = ticker.history(period=resolved_period, interval=timeframe, auto_adjust=False)
            candles = dataframe_to_candles(df)
            return candles
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries:
                sleep_s = retry_backoff * (2 ** attempt)
                logger.warning(
                    "Retry %d/%d fetching %s (%s): %s",
                    attempt + 1,
                    max_retries,
                    yf_symbol,
                    timeframe,
                    exc,
                )
                time.sleep(sleep_s)

    logger.error("Failed to fetch %s (%s): %s", yf_symbol, timeframe, last_exc)
    return []


def warmup_symbol_buffers(
    buffer: MultiTimeframeBuffer,
    symbol: str,
    timeframes: Iterable[str] = TIMEFRAMES,
    delay: float = 0.2,
) -> Dict[str, int]:
    """Fetch and seed all requested timeframes for a symbol into MultiTimeframeBuffer."""
    counts: Dict[str, int] = {}
    tf_list = list(timeframes)
    for idx, tf in enumerate(tf_list):
        candles = fetch_ohlcv_history(symbol, tf)
        buffer.seed(symbol, tf, candles)
        counts[tf] = len(buffer.get_candles(symbol, tf))
        if idx < len(tf_list) - 1 and delay > 0:
            time.sleep(delay)
    return counts
