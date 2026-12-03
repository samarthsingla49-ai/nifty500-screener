"""Check 2: Independent pandas math audit for SMA crossovers and volume ratio."""

from __future__ import annotations

import asyncio
import sys
from datetime import timedelta, timezone
from typing import Dict, List, Optional, Tuple

import pandas as pd

from backend.market_data.feeds.upstox_adapter import (
    fetch_upstox_timeframe_candles,
    isin_to_upstox_key,
    load_upstox_access_token,
)
from backend.market_data.models import Candle
from backend.signals.engine import (
    SIGNAL_BEARISH_5_20,
    SIGNAL_BULLISH_5_20,
    SignalEngine,
    SignalEvent,
)

IST = timezone(timedelta(hours=5, minutes=30))

AUDIT_STOCKS: Dict[str, str] = {
    "RELIANCE": "INE002A01018",
    "TCS": "INE467B01029",
    "HDFCBANK": "INE040A01034",
}


async def find_latest_5_20_crossover(
    token: str,
) -> Optional[Tuple[str, List[Candle], int, SignalEvent]]:
    """Fetch 250+ Upstox 5m candles and locate the most recent 5/20 crossover."""
    best: Optional[Tuple[str, List[Candle], int, SignalEvent]] = None

    for symbol, isin in AUDIT_STOCKS.items():
        inst_key = isin_to_upstox_key(isin)
        candles = await fetch_upstox_timeframe_candles(
            access_token=token,
            instrument_key=inst_key,
            timeframe="5m",
            rate_limit_delay=0.12,
            include_intraday=True,
        )
        if len(candles) < 220:
            continue

        engine = SignalEngine(volume_threshold=1.5)
        for idx in range(20, len(candles) - 1):
            window = candles[: idx + 1]
            events = engine.evaluate(symbol, "5m", window, fundamental_score=80.0, mode="LIVE")
            for ev in events:
                if ev.signal_type in (SIGNAL_BULLISH_5_20, SIGNAL_BEARISH_5_20):
                    if best is None or ev.timestamp > best[3].timestamp:
                        best = (symbol, candles, idx, ev)

    return best


def verify_with_pandas(symbol: str, candles: List[Candle], cross_idx: int, ev: SignalEvent) -> None:
    """Independently recompute SMAs and volume_ratio with pandas and assert 4-decimal match."""
    df = pd.DataFrame(
        [
            {
                "timestamp": c.timestamp,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]
    )

    df["sma5"] = df["close"].rolling(5).mean()
    df["sma20"] = df["close"].rolling(20).mean()
    df["sma50"] = df["close"].rolling(50).mean()
    df["sma200"] = df["close"].rolling(200).mean()
    df["prev_20_vol_mean"] = df["volume"].shift(1).rolling(20).mean()
    df["vol_ratio"] = df["volume"] / df["prev_20_vol_mean"]

    row = df.iloc[cross_idx]
    prev_row = df.iloc[cross_idx - 1]

    # 1. Verify exact crossover transition
    if ev.signal_type == SIGNAL_BULLISH_5_20:
        assert prev_row["sma5"] <= prev_row["sma20"], "Prev SMA5 > Prev SMA20 on bullish cross"
        assert row["sma5"] > row["sma20"], "Curr SMA5 <= Curr SMA20 on bullish cross"
    else:
        assert prev_row["sma5"] >= prev_row["sma20"], "Prev SMA5 < Prev SMA20 on bearish cross"
        assert row["sma5"] < row["sma20"], "Curr SMA5 >= Curr SMA20 on bearish cross"

    # 2. Verify trigger price & volume_ratio match to 4 decimal places
    assert abs(ev.trigger_price - round(float(row["close"]), 2)) < 1e-4
    pd_vol_ratio = float(row["vol_ratio"]) if pd.notna(row["vol_ratio"]) and row["prev_20_vol_mean"] > 0 else 0.0
    assert abs(ev.volume_ratio - pd_vol_ratio) < 1e-4, (
        f"Volume ratio mismatch: engine={ev.volume_ratio}, pandas={pd_vol_ratio}"
    )

    # 3. Verify no duplicate same-direction signal fires on the immediately following candle
    next_engine = SignalEngine(volume_threshold=1.5)
    next_events = next_engine.evaluate(symbol, "5m", candles[: cross_idx + 2], mode="LIVE")
    dup_same = [e for e in next_events if e.signal_type == ev.signal_type]
    assert not dup_same, f"Duplicate {ev.signal_type} fired on next candle!"

    ist_ts = ev.timestamp.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    print("=== Check 2: Math Spot-Check (PASS) ===")
    print(f"Symbol         : {symbol}")
    print(f"Timeframe      : 5m")
    print(f"IST Timestamp  : {ist_ts}")
    print(f"Signal Type    : {ev.signal_type}")
    print(f"Trigger Price  : {ev.trigger_price:.2f} (pandas close: {row['close']:.4f})")
    print(f"SMA 5 (prev->c): {prev_row['sma5']:.4f} -> {row['sma5']:.4f}")
    print(f"SMA 20(prev->c): {prev_row['sma20']:.4f} -> {row['sma20']:.4f}")
    print(f"SMA 50         : {row['sma50']:.4f}")
    print(f"SMA 200        : {row['sma200']:.4f}")
    print(f"Volume Ratio   : {ev.volume_ratio:.4f}x (pandas: {pd_vol_ratio:.4f}x)")
    print("Next-Candle Dup: None (verified)")


def main() -> int:
    token = load_upstox_access_token()
    if not token:
        print("ERROR: UPSTOX_ACCESS_TOKEN not set", file=sys.stderr)
        return 1

    found = asyncio.run(find_latest_5_20_crossover(token))
    if found is None:
        print("ERROR: No 5/20 crossover found in recent 5m candles.", file=sys.stderr)
        return 1

    symbol, candles, cross_idx, ev = found
    verify_with_pandas(symbol, candles, cross_idx, ev)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
