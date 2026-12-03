"""WebSocket ConnectionManager for broadcasting live signals and heartbeats."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket clients for /ws/live."""

    def __init__(self) -> None:
        self._connections: List[WebSocket] = []

    @property
    def active_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self._connections:
            self._connections.remove(websocket)

    async def broadcast_json(self, payload: Dict[str, Any]) -> None:
        """Broadcast a JSON message to all connected clients, pruning dead sockets."""
        stale: List[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception as exc:
                logger.debug("WebSocket send failed, removing client: %s", exc)
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws)
