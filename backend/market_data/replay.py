"""Market Replay Simulator for multi-timeframe SMA crossover signals."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from tabulate import tabulate

from backend.fundamentals.db import DEFAULT_DB_PATH
from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.loader import fetch_ohlcv_history
from backend.market_data.models import TIMEFRAMES, Candle
from backend.signals.db import get_fundamental_scores_map, get_signals_connection, insert_signal
from backend.signals.engine import SignalEngine, SignalEvent

logger = logging.getLogger(__name__)


def format_signals_table(events: List[SignalEvent]) -> str:
    """Format triggered SignalEvent records as a summary table."""
    if not events:
        return "No crossover signals triggered during replay."

    rows = []
    for ev in events:
        f_score = f"{ev.fundamental_score:.1f}" if ev.fundamental_score is not None else "N/A"
        vol_str = f"{ev.volume_ratio:.2f}x" + (" *" if ev.volume_confirmed else "")
        rows.append(
            [
                ev.symbol,
                ev.timeframe,
                ev.signal_type,
                f"{ev.trigger_price:.2f}",
                vol_str,
                f_score,
                ev.confluence_tag,
                ev.timestamp.strftime("%Y-%m-%d %H:%M"),
            ]
        )

    headers = [
        "Symbol",
        "Timeframe",
        "Signal Type",
        "Price",
        "Volume Ratio",
        "Fundamental Score",
        "Confluence",
        "Timestamp",
    ]
    return tabulate(rows, headers=headers, tablefmt="rounded_outline")


def run_replay(
    limit: Optional[int] = 10,
    symbols: Optional[List[str]] = None,
    speed: float = 50.0,
    replay_bars: int = 120,
    volume_threshold: float = 1.5,
    delay: float = 0.2,
    db_path: Optional[Path] = None,
) -> List[SignalEvent]:
    """Warm up historical buffers and replay 5m candles chronologically."""
    conn = get_signals_connection(db_path or DEFAULT_DB_PATH)
    triggered_signals: List[SignalEvent] = []

    try:
        scores_map = get_fundamental_scores_map(conn)
        if symbols:
            target_symbols = [s.strip().upper() for s in symbols if s.strip()]
        else:
            all_syms = list(scores_map.keys())
            target_symbols = all_syms[:limit] if (limit is not None and limit > 0) else all_syms

        if not target_symbols:
            print("No symbols found in screener.db. Run Part 1 CLI first or pass --symbols.", file=sys.stderr)
            return []

        buffer = MultiTimeframeBuffer(maxlen=300)
        engine = SignalEngine(volume_threshold=volume_threshold)
        replay_stream: List[Tuple[object, str, Candle]] = []

        for idx, sym in enumerate(target_symbols, start=1):
            logger.info("[%d/%d] Warming up historical candles for %s...", idx, len(target_symbols), sym)
            candles_5m = fetch_ohlcv_history(sym, "5m")
            if not candles_5m:
                logger.warning("Skipping %s: no 5m candles returned.", sym)
                continue

            if len(candles_5m) > replay_bars:
                warmup_5m = candles_5m[:-replay_bars]
                stream_5m = candles_5m[-replay_bars:]
            else:
                warmup_5m = []
                stream_5m = candles_5m

            replay_start_ts = stream_5m[0].timestamp
            buffer.seed(sym, "5m", warmup_5m)

            # Warm up higher timeframes strictly prior to replay_start_ts (no lookahead)
            for htf in ("15m", "1h", "1d"):
                if delay > 0:
                    time.sleep(delay)
                htf_candles = fetch_ohlcv_history(sym, htf)
                prior_htf = [c for c in htf_candles if c.timestamp < replay_start_ts]
                buffer.seed(sym, htf, prior_htf)
                engine.update_trend_state(sym, htf, buffer.get_candles(sym, htf))

            engine.update_trend_state(sym, "5m", buffer.get_candles(sym, "5m"))

            for c in stream_5m:
                replay_stream.append((c.timestamp, sym, c))

            if idx < len(target_symbols) and delay > 0:
                time.sleep(delay)

        replay_stream.sort(key=lambda item: (item[0], item[1]))
        logger.info("Starting chronological replay of %d 5m candles across %d stocks (speed=%.1f/s)...",
                    len(replay_stream), len(target_symbols), speed)

        sleep_interval = (1.0 / speed) if speed > 0 else 0.0

        for _, sym, candle_5m in replay_stream:
            closed_events = buffer.ingest_5m_candle(sym, candle_5m)
            for tf, _closed_bar in closed_events:
                tf_candles = buffer.get_candles(sym, tf)
                signals = engine.evaluate(
                    symbol=sym,
                    timeframe=tf,
                    candles=tf_candles,
                    fundamental_score=scores_map.get(sym),
                    mode="REPLAY",
                )
                for sig in signals:
                    insert_signal(conn, sig)
                    triggered_signals.append(sig)
                    f_str = f"{sig.fundamental_score:.1f}" if sig.fundamental_score is not None else "N/A"
                    print(
                        f"[ALERT] {sig.timestamp.strftime('%Y-%m-%d %H:%M')} | "
                        f"{sig.symbol:<10} | {sig.timeframe:<3} | {sig.signal_type:<19} | "
                        f"Px={sig.trigger_price:.2f} | Vol={sig.volume_ratio:.2f}x "
                        f"({'CONF' if sig.volume_confirmed else 'LOW'}) | "
                        f"Fund={f_str} | {sig.confluence_tag}"
                    )

            if sleep_interval > 0:
                time.sleep(sleep_interval)

        print("\n=== Market Replay Signal Summary ===")
        print(format_signals_table(triggered_signals))
        print(f"\nTotal signals logged to {db_path or DEFAULT_DB_PATH}: {len(triggered_signals)}")
    finally:
        conn.close()

    return triggered_signals


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Nifty 500 Market Replay Simulator")
    parser.add_argument("--limit", type=int, default=10, help="Number of top-scored stocks from screener.db")
    parser.add_argument("--symbols", type=str, default=None, help="Comma-separated NSE symbols to replay")
    parser.add_argument("--speed", type=float, default=50.0, help="Replay speed in candles/sec (0 = instant)")
    parser.add_argument("--replay-bars", type=int, default=120, help="Trailing 5m bars per stock to replay")
    parser.add_argument("--volume-threshold", type=float, default=1.5, help="Volume confirmation multiple")
    parser.add_argument("--delay", type=float, default=0.2, help="Rate-limit delay during historical warm-up")
    parser.add_argument("--db-path", type=str, default=None, help="Override SQLite database path")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    symbols_list = args.symbols.split(",") if args.symbols else None
    db_path = Path(args.db_path) if args.db_path else None

    run_replay(
        limit=args.limit,
        symbols=symbols_list,
        speed=args.speed,
        replay_bars=args.replay_bars,
        volume_threshold=args.volume_threshold,
        delay=args.delay,
        db_path=db_path,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
