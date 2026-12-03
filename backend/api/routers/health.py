"""Health endpoint returning FeedManager status."""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.api.schemas import HealthResponse
from backend.market_data.feeds.manager import FeedManager

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def get_health(request: Request) -> HealthResponse:
    fm: FeedManager = request.app.state.feed_manager
    st = fm.status()
    return HealthResponse(
        status="ok",
        mode=fm.active_mode,
        running=st.running,
        tracked_stocks=st.tracked_stocks,
        upstox_configured=fm.upstox_configured,
        last_tick_at=st.last_tick_at,
        fallback_reason=fm.fallback_reason,
        status_message=st.status_message,
    )
