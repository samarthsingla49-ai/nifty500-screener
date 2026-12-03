"""SQLite persistence for technical crossover signals in screener.db."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.fundamentals.db import DEFAULT_DB_PATH, get_connection
from backend.signals.engine import SignalEvent

_SIGNALS_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    trigger_price REAL NOT NULL,
    volume_ratio REAL NOT NULL,
    volume_confirmed INTEGER NOT NULL,
    fundamental_score REAL,
    confluence_tag TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    mode TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_signals_symbol_tf_ts
ON signals(symbol, timeframe, timestamp);
"""


def get_signals_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Open screener.db connection and ensure both Part 1 and `signals` tables exist."""
    conn = get_connection(db_path or DEFAULT_DB_PATH)
    conn.executescript(_SIGNALS_SCHEMA_SQL)
    return conn


def get_fundamental_scores_map(conn: sqlite3.Connection, limit: Optional[int] = None) -> Dict[str, float]:
    """Load symbol -> total_score mapping from Part 1's fundamental_scores table."""
    query = "SELECT symbol, total_score FROM fundamental_scores ORDER BY total_score DESC, symbol ASC"
    if limit is not None and limit > 0:
        rows = conn.execute(f"{query} LIMIT ?", (limit,)).fetchall()
    else:
        rows = conn.execute(query).fetchall()
    return {str(row["symbol"]).upper(): float(row["total_score"]) for row in rows}


def insert_signal(conn: sqlite3.Connection, event: SignalEvent) -> int:
    """Insert a detected SignalEvent into the signals table and return its row id."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ts_iso = event.timestamp.isoformat() if isinstance(event.timestamp, datetime) else str(event.timestamp)

    with conn:
        cur = conn.execute(
            """
            INSERT INTO signals (
                symbol, timeframe, signal_type, trigger_price,
                volume_ratio, volume_confirmed, fundamental_score,
                confluence_tag, timestamp, mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.symbol,
                event.timeframe,
                event.signal_type,
                event.trigger_price,
                event.volume_ratio,
                int(event.volume_confirmed),
                event.fundamental_score,
                event.confluence_tag,
                ts_iso,
                event.mode,
                now_iso,
            ),
        )
        return int(cur.lastrowid)


def get_recent_signals(conn: sqlite3.Connection, limit: int = 50) -> List[Dict[str, Any]]:
    """Fetch recent logged signals from SQLite."""
    rows = conn.execute(
        """
        SELECT id, symbol, timeframe, signal_type, trigger_price,
               volume_ratio, volume_confirmed, fundamental_score,
               confluence_tag, timestamp, mode, created_at
        FROM signals
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
