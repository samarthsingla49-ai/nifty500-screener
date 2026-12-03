"""Mode switching REST endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.api.schemas import ModeSwitchRequest, ModeSwitchResponse
from backend.market_data.feeds.manager import FeedManager

router = APIRouter(prefix="/api", tags=["mode"])


@router.post("/mode", response_model=ModeSwitchResponse)
async def switch_mode(request: Request, body: ModeSwitchRequest) -> ModeSwitchResponse:
    fm: FeedManager = request.app.state.feed_manager
    status = await fm.switch_mode(
        requested_mode=body.mode,
        volume_threshold=body.volume_threshold,
        replay_speed=body.replay_speed,
        stock_limit=body.stock_limit,
    )
    return ModeSwitchResponse(
        requested_mode=body.mode,
        active_mode=fm.active_mode,
        running=status.running,
        volume_threshold=fm.engine.volume_threshold,
        upstox_configured=fm.upstox_configured,
        fallback_reason=fm.fallback_reason,
    )
