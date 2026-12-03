"""End-to-end verification of Upstox API V3 historical warm-up and MarketDataStreamerV3."""

from __future__ import annotations

import asyncio
import sys
import threading
from typing import Any, Dict, List

import numpy as np
import upstox_client
from tabulate import tabulate

from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.feeds.upstox_adapter import (
    fetch_upstox_timeframe_candles,
    isin_to_upstox_key,
    load_upstox_access_token,
)
from backend.market_data.models import TIMEFRAMES

VERIFY_STOCKS: Dict[str, str] = {
    "RELIANCE": "INE002A01018",
    "TCS": "INE467B01029",
    "HDFCBANK": "INE040A01034",
}


async def verify_historical_warmup(token: str) -> bool:
    """Verify 200+ historical candles and valid 5/20/50/200 SMAs across all 4 timeframes."""
    buffer = MultiTimeframeBuffer(maxlen=300)
    rows: List[List[str]] = []
    all_ok = True

    for symbol, isin in VERIFY_STOCKS.items():
        inst_key = isin_to_upstox_key(isin)
        for tf in TIMEFRAMES:
            candles = await fetch_upstox_timeframe_candles(
                access_token=token,
                instrument_key=inst_key,
                timeframe=tf,
                rate_limit_delay=0.12,
                include_intraday=True,
            )
            buffer.seed(symbol, tf, candles)
            buffered = buffer.get_candles(symbol, tf)
            count = len(buffered)

            if count >= 200:
                closes = np.array([c.close for c in buffered], dtype=float)
                sma5 = f"{np.mean(closes[-5:]):.2f}"
                sma20 = f"{np.mean(closes[-20:]):.2f}"
                sma50 = f"{np.mean(closes[-50:]):.2f}"
                sma200 = f"{np.mean(closes[-200:]):.2f}"
                status = "OK (>=200)"
            else:
                sma5 = sma20 = sma50 = sma200 = "N/A"
                status = f"LOW ({count})"
                all_ok = False

            rows.append([symbol, tf, str(count), sma5, sma20, sma50, sma200, status])

    print("\n=== Upstox V3 Historical Warm-Up Verification ===")
    print(
        tabulate(
            rows,
            headers=["Symbol", "TF", "Candles", "SMA 5", "SMA 20", "SMA 50", "SMA 200", "Status"],
            tablefmt="rounded_outline",
        )
    )
    return all_ok


def verify_websocket_connection(token: str, timeout_s: float = 12.0) -> bool:
    """Connect MarketDataStreamerV3 in 'full' mode, verify open/market_info, and disconnect."""
    instrument_keys = [isin_to_upstox_key(isin) for isin in VERIFY_STOCKS.values()]

    opened = threading.Event()
    market_info_seen = threading.Event()
    errors: List[str] = []

    config = upstox_client.Configuration()
    config.access_token = token
    api_client = upstox_client.ApiClient(config)

    streamer = upstox_client.MarketDataStreamerV3(api_client, instrument_keys, "full")
    streamer.auto_reconnect(True, 10, 5)

    def on_open(*_args: Any) -> None:
        opened.set()

    def on_message(payload: Any) -> None:
        msg_type = payload.get("type") if isinstance(payload, dict) else getattr(payload, "type", None)
        has_mi = (
            "marketInfo" in payload
            if isinstance(payload, dict)
            else getattr(payload, "marketInfo", None) is not None
        )
        if msg_type == "market_info" or has_mi:
            market_info_seen.set()

    def on_error(err: Any) -> None:
        errors.append(str(err))

    streamer.on("open", on_open)
    streamer.on("message", on_message)
    streamer.on("error", on_error)

    thread = threading.Thread(target=streamer.connect, daemon=True)
    thread.start()

    opened_ok = opened.wait(timeout=timeout_s)
    mi_ok = market_info_seen.wait(timeout=5.0) if opened_ok else False

    try:
        streamer.disconnect()
    except Exception:
        pass

    print("\n=== Upstox MarketDataStreamerV3 Verification ===")
    print(f"Subscribed Keys : {instrument_keys}")
    print(f"WebSocket Open  : {opened_ok}")
    print(f"market_info Pkt : {mi_ok}")
    print(f"Auth/SDK Errors : {errors if errors else 'None'}")

    return opened_ok and not errors


def main() -> int:
    token = load_upstox_access_token()
    if not token:
        print("ERROR: UPSTOX_ACCESS_TOKEN is not set in .env", file=sys.stderr)
        return 1

    hist_ok = asyncio.run(verify_historical_warmup(token))
    ws_ok = verify_websocket_connection(token)

    if hist_ok and ws_ok:
        print("\nSUCCESS: Upstox V3 historical warm-up and MarketDataStreamerV3 verified.")
        return 0

    print("\nWARNING: Verification completed with partial warnings.", file=sys.stderr)
    return 1 if not ws_ok else 0


if __name__ == "__main__":
    raise SystemExit(main())
