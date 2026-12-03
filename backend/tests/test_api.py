"""Tests for Part 3: FastAPI REST endpoints, WebSocket /ws/live, FeedManager, and adapters."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.api.main import create_app
from backend.fundamentals.db import upsert_stock_result
from backend.fundamentals.fetcher import FundamentalMetrics
from backend.fundamentals.scorer import score_fundamentals
from backend.fundamentals.universe import StockConstituent
from backend.market_data.buffer import MultiTimeframeBuffer
from backend.market_data.feeds.base import FeedMode
from backend.market_data.feeds.upstox_adapter import (
    UpstoxLiveAdapter,
    build_date_chunks,
    build_isin_key_map,
    encode_instrument_key,
    extract_upstox_ltpc,
    isin_to_upstox_key,
)
from backend.market_data.feeds.yfinance_poller import parse_chunked_download_df
from backend.signals.db import get_signals_connection, insert_signal
from backend.signals.engine import SIGNAL_BULLISH_5_20, SignalEngine, SignalEvent


def _seed_test_db(db_path: Path) -> None:
    """Populate a temporary screener.db with 2 stocks and 2 signals."""
    conn = get_signals_connection(db_path)
    try:
        s1 = StockConstituent("APL Apollo Tubes Ltd.", "Capital Goods", "APLAPOLLO", "INE702C01027")
        m1 = FundamentalMetrics(
            symbol="APLAPOLLO",
            yf_sector="Industrials",
            roe=25.0,
            roce=28.0,
            operating_margin=16.0,
            net_margin=10.0,
            margin_consistency=0.9,
            revenue_growth=15.0,
            eps_growth=20.0,
            debt_to_equity=0.2,
            interest_coverage=10.0,
            free_cash_flow=1000.0,
            pe_ratio=25.0,
            peg_ratio=1.2,
            promoter_holding=50.0,
            institutional_holding=25.0,
        )
        upsert_stock_result(conn, s1, m1, score_fundamentals(m1, nse_industry=s1.industry))

        s2 = StockConstituent("AU Small Finance Bank Ltd.", "Financial Services", "AUBANK", "INE949L01017")
        m2 = FundamentalMetrics(
            symbol="AUBANK",
            yf_sector="Financial Services",
            roe=16.0,
            roce=2.0,
            operating_margin=22.0,
            net_margin=15.0,
            margin_consistency=0.9,
            revenue_growth=25.0,
            eps_growth=30.0,
            debt_to_equity=6.0,
            interest_coverage=1.2,
            free_cash_flow=5000.0,
            pe_ratio=22.0,
            peg_ratio=1.0,
            promoter_holding=25.0,
            institutional_holding=40.0,
        )
        upsert_stock_result(conn, s2, m2, score_fundamentals(m2, nse_industry=s2.industry))

        insert_signal(
            conn,
            SignalEvent(
                symbol="APLAPOLLO",
                timeframe="5m",
                signal_type=SIGNAL_BULLISH_5_20,
                trigger_price=1520.0,
                volume_ratio=2.1,
                volume_confirmed=True,
                fundamental_score=90.0,
                confluence_tag="HIGH_CONFLUENCE",
                timestamp=datetime(2026, 11, 30, 10, 15, tzinfo=timezone.utc),
                mode="REPLAY",
            ),
        )
        insert_signal(
            conn,
            SignalEvent(
                symbol="AUBANK",
                timeframe="15m",
                signal_type=SIGNAL_BULLISH_5_20,
                trigger_price=990.0,
                volume_ratio=0.9,
                volume_confirmed=False,
                fundamental_score=82.5,
                confluence_tag="STANDARD",
                timestamp=datetime(2026, 11, 30, 10, 30, tzinfo=timezone.utc),
                mode="REPLAY",
            ),
        )
    finally:
        conn.close()


def test_rest_endpoints_health_fundamentals_signals(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify /api/health, /api/fundamentals, /api/fundamentals/{symbol}, and /api/signals."""
    monkeypatch.setenv("FEED_MODE", "REPLAY")
    monkeypatch.setenv("UPSTOX_ACCESS_TOKEN", "")
    db_path = tmp_path / "screener.db"
    _seed_test_db(db_path)

    app = create_app(db_path=db_path, auto_start_adapter=False)
    with TestClient(app) as client:
        # 1. /api/health
        h = client.get("/api/health")
        assert h.status_code == 200
        h_json = h.json()
        assert h_json["status"] == "ok"
        assert h_json["mode"] == "REPLAY"
        assert h_json["upstox_configured"] is False

        # 2. /api/fundamentals with filters
        f_all = client.get("/api/fundamentals?limit=10")
        assert f_all.status_code == 200
        assert len(f_all.json()) == 2

        f_fin = client.get("/api/fundamentals?sector=Financial&min_score=70")
        assert f_fin.status_code == 200
        assert len(f_fin.json()) == 1
        assert f_fin.json()[0]["symbol"] == "AUBANK"

        # 3. /api/fundamentals/{symbol}
        detail = client.get("/api/fundamentals/APLAPOLLO")
        assert detail.status_code == 200
        d_json = detail.json()
        assert d_json["symbol"] == "APLAPOLLO"
        assert d_json["profitability_pass"] is True

        missing = client.get("/api/fundamentals/DOESNOTEXIST")
        assert missing.status_code == 404

        # 4. /api/signals with filters
        sig_all = client.get("/api/signals")
        assert sig_all.status_code == 200
        assert len(sig_all.json()) == 2

        sig_conf = client.get("/api/signals?confluence_only=true&volume_confirmed=true&timeframe=5m")
        assert sig_conf.status_code == 200
        assert len(sig_conf.json()) == 1
        assert sig_conf.json()[0]["symbol"] == "APLAPOLLO"


def test_mode_switching_and_live_fallback_without_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify POST /api/mode (REPLAY <-> POLLING) and graceful fallback when LIVE has no token."""
    monkeypatch.setenv("FEED_MODE", "REPLAY")
    monkeypatch.setenv("UPSTOX_ACCESS_TOKEN", "")
    db_path = tmp_path / "screener.db"
    _seed_test_db(db_path)

    app = create_app(db_path=db_path, auto_start_adapter=False)
    with TestClient(app) as client:
        # Switch REPLAY -> POLLING
        res_poll = client.post(
            "/api/mode",
            json={"mode": "POLLING", "volume_threshold": 1.8, "stock_limit": 20},
        )
        assert res_poll.status_code == 200
        assert res_poll.json()["active_mode"] == "POLLING"
        assert res_poll.json()["volume_threshold"] == 1.8

        # Switch POLLING -> REPLAY
        res_rep = client.post(
            "/api/mode",
            json={"mode": "REPLAY", "volume_threshold": 1.5, "replay_speed": 40.0, "stock_limit": 10},
        )
        assert res_rep.status_code == 200
        assert res_rep.json()["active_mode"] == "REPLAY"

        # Request LIVE without UPSTOX_ACCESS_TOKEN -> graceful fallback (POLLING or REPLAY)
        res_live = client.post("/api/mode", json={"mode": "LIVE"})
        assert res_live.status_code == 200
        body = res_live.json()
        assert body["requested_mode"] == "LIVE"
        assert body["active_mode"] in ("POLLING", "REPLAY")
        assert body["upstox_configured"] is False
        assert body["fallback_reason"] is not None


def test_yfinance_poller_chunked_parsing_and_upstox_isin_mapping(tmp_path: Path) -> None:
    """Verify mocked yf.download MultiIndex parsing and ISIN -> Upstox key mapping."""
    idx = pd.date_range("2026-11-30 09:15", periods=2, freq="5min", tz="UTC")
    cols = pd.MultiIndex.from_tuples(
        [
            ("TCS.NS", "Open"),
            ("TCS.NS", "High"),
            ("TCS.NS", "Low"),
            ("TCS.NS", "Close"),
            ("TCS.NS", "Volume"),
            ("INFY.NS", "Open"),
            ("INFY.NS", "High"),
            ("INFY.NS", "Low"),
            ("INFY.NS", "Close"),
            ("INFY.NS", "Volume"),
        ]
    )
    mock_df = pd.DataFrame(
        [
            [4000.0, 4010.0, 3995.0, 4005.0, 12000.0, 1800.0, 1805.0, 1798.0, 1802.0, 9000.0],
            [4005.0, 4015.0, 4002.0, 4012.0, 15000.0, 1802.0, 1810.0, 1800.0, 1808.0, 11000.0],
        ],
        index=idx,
        columns=cols,
    )

    parsed = parse_chunked_download_df(mock_df, ["TCS.NS", "INFY.NS"])
    assert "TCS" in parsed and "INFY" in parsed
    assert len(parsed["TCS"]) == 2
    assert parsed["TCS"][-1].close == 4012.0
    assert parsed["INFY"][-1].volume == 11000.0

    # Upstox ISIN mapping & LTPC extraction
    assert isin_to_upstox_key("ine467b01029") == "NSE_EQ|INE467B01029"

    db_path = tmp_path / "screener.db"
    _seed_test_db(db_path)
    conn = get_signals_connection(db_path)
    try:
        key_map = build_isin_key_map(conn)
        assert key_map["APLAPOLLO"] == "NSE_EQ|INE702C01027"
        assert key_map["AUBANK"] == "NSE_EQ|INE949L01017"
    finally:
        conn.close()

    mock_payload = {
        "feeds": {
            "NSE_EQ|INE702C01027": {
                "fullFeed": {
                    "marketFF": {
                        "ltpc": {"ltp": 1535.5, "ltt": "1732944000000"},
                        "vtt": 45000,
                    }
                }
            }
        }
    }
    extracted = extract_upstox_ltpc(mock_payload, "NSE_EQ|INE702C01027")
    assert extracted is not None
    ltp, vol, _ = extracted
    assert ltp == 1535.5
    assert vol == 45000.0


def test_upstox_url_encoding_chunking_and_market_closed_status(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Upstox instrument key URL-encoding, <=28-day chunking, and market-closed status."""
    assert encode_instrument_key("NSE_EQ|INE002A01018") == "NSE_EQ%7CINE002A01018"

    chunks = build_date_chunks(date(2026, 12, 1), total_days=56, max_chunk_days=28)
    assert len(chunks) >= 2
    for f_str, t_str in chunks:
        delta = (date.fromisoformat(t_str) - date.fromisoformat(f_str)).days
        assert 0 <= delta <= 28

    monkeypatch.setattr("backend.market_data.feeds.upstox_adapter.is_nse_market_hours", lambda: False)

    async def _noop(_ev):
        return None

    adapter = UpstoxLiveAdapter(
        access_token="dummy-token-not-used",
        buffer=MultiTimeframeBuffer(),
        engine=SignalEngine(),
        on_signal=_noop,
    )
    adapter._running = True
    adapter._handle_sdk_open()
    st = adapter.status()
    assert st.running is True
    assert st.error is None
    assert st.status_message == "Connected to Upstox — Market Closed"


def test_websocket_live_receives_broadcast_signal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify /ws/live connects and receives JSON signal events broadcast by FeedManager."""
    monkeypatch.setenv("FEED_MODE", "REPLAY")
    monkeypatch.setenv("UPSTOX_ACCESS_TOKEN", "")
    db_path = tmp_path / "screener.db"
    _seed_test_db(db_path)

    app = create_app(db_path=db_path, auto_start_adapter=False)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/live") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "connected"
            assert hello["data"]["mode"] == "REPLAY"

            # Trigger a signal through FeedManager._handle_signal
            event = SignalEvent(
                symbol="APLAPOLLO",
                timeframe="5m",
                signal_type=SIGNAL_BULLISH_5_20,
                trigger_price=1540.0,
                volume_ratio=2.5,
                volume_confirmed=True,
                fundamental_score=90.0,
                confluence_tag="HIGH_CONFLUENCE",
                timestamp=datetime(2026, 11, 30, 11, 0, tzinfo=timezone.utc),
                mode="REPLAY",
            )
            asyncio.run(app.state.feed_manager._handle_signal(event))

            msg = ws.receive_json()
            assert msg["type"] == "signal"
            assert msg["data"]["symbol"] == "APLAPOLLO"
            assert msg["data"]["confluence_tag"] == "HIGH_CONFLUENCE"
            assert msg["data"]["volume_confirmed"] is True
