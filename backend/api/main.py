"""FastAPI application entry point for Nifty 500 Screener (Part 3)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routers import fundamentals, health, mode, signals
from backend.api.ws import ConnectionManager
from backend.fundamentals.db import DEFAULT_DB_PATH
from backend.market_data.feeds.manager import FeedManager


async def _heartbeat_loop(ws_manager: ConnectionManager, feed_manager: FeedManager, interval_s: float = 15.0) -> None:
    """Periodically broadcast mode & heartbeat status to connected WS clients."""
    while True:
        await asyncio.sleep(interval_s)
        if ws_manager.active_count > 0:
            st = feed_manager.status()
            await ws_manager.broadcast_json(
                {
                    "type": "heartbeat",
                    "data": {
                        "mode": feed_manager.active_mode.value,
                        "running": st.running,
                        "tracked_stocks": st.tracked_stocks,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                }
            )


def create_app(
    db_path: Optional[Path] = None,
    auto_start_adapter: bool = True,
) -> FastAPI:
    """Application factory for production and testing."""
    resolved_db = db_path or DEFAULT_DB_PATH
    ws_manager = ConnectionManager()
    feed_manager = FeedManager(
        ws_manager=ws_manager,
        db_path=resolved_db,
        auto_start_adapter=auto_start_adapter,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db_path = resolved_db
        app.state.ws_manager = ws_manager
        app.state.feed_manager = feed_manager
        await feed_manager.start()
        hb_task = asyncio.create_task(_heartbeat_loop(ws_manager, feed_manager))
        try:
            yield
        finally:
            hb_task.cancel()
            try:
                await hb_task
            except asyncio.CancelledError:
                pass
            await feed_manager.stop()

    application = FastAPI(
        title="Nifty 500 Stock Screener API",
        version="0.3.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router)
    application.include_router(fundamentals.router)
    application.include_router(signals.router)
    application.include_router(mode.router)

    @application.websocket("/ws/live")
    async def websocket_live(websocket: WebSocket) -> None:
        await ws_manager.connect(websocket)
        st = feed_manager.status()
        await websocket.send_json(
            {
                "type": "connected",
                "data": {
                    "mode": feed_manager.active_mode.value,
                    "running": st.running,
                    "tracked_stocks": st.tracked_stocks,
                },
            }
        )
        try:
            while True:
                # Keep connection alive and handle optional client pings
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect(websocket)

    return application


app = create_app()
