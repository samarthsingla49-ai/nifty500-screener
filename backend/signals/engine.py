"""SMA Crossover, Volume Confirmation, and Multi-Timeframe Confluence Engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np

from backend.market_data.models import Candle

SIGNAL_BULLISH_5_20 = "BULLISH_5_20"
SIGNAL_BEARISH_5_20 = "BEARISH_5_20"
SIGNAL_GOLDEN_CROSS = "GOLDEN_CROSS_50_200"
SIGNAL_DEATH_CROSS = "DEATH_CROSS_50_200"

BULLISH_SIGNALS = {SIGNAL_BULLISH_5_20, SIGNAL_GOLDEN_CROSS}


@dataclass(frozen=True)
class TrendState:
    """Tracks current SMA trend alignment for a (symbol, timeframe)."""

    sma5_above_20: bool
    sma50_above_200: Optional[bool] = None

    @property
    def is_uptrend(self) -> bool:
        """True if short-term trend is bullish and long-term (if available) is not bearish."""
        if self.sma50_above_200 is not None:
            return self.sma5_above_20 and self.sma50_above_200
        return self.sma5_above_20


@dataclass(frozen=True)
class SignalEvent:
    """Represents a detected technical crossover signal."""

    symbol: str
    timeframe: str
    signal_type: str
    trigger_price: float
    volume_ratio: float
    volume_confirmed: bool
    fundamental_score: Optional[float]
    confluence_tag: str
    timestamp: datetime
    mode: str = "REPLAY"


class SignalEngine:
    """Computes SMAs, detects fresh crossovers, and evaluates multi-timeframe confluence."""

    def __init__(
        self,
        volume_threshold: float = 1.5,
        confluence_min_score: float = 70.0,
    ) -> None:
        self.volume_threshold = volume_threshold
        self.confluence_min_score = confluence_min_score
        self._trend_states: Dict[Tuple[str, str], TrendState] = {}

    def get_trend_state(self, symbol: str, timeframe: str) -> Optional[TrendState]:
        """Return the latest recorded TrendState for (symbol, timeframe)."""
        return self._trend_states.get((symbol.upper(), timeframe))

    def update_trend_state(self, symbol: str, timeframe: str, candles: List[Candle]) -> Optional[TrendState]:
        """Compute and store current TrendState from a candle list without emitting signals."""
        if len(candles) < 20:
            return None
        closes = np.array([c.close for c in candles], dtype=float)
        sma5 = float(np.mean(closes[-5:]))
        sma20 = float(np.mean(closes[-20:]))

        sma50_above_200: Optional[bool] = None
        if len(closes) >= 200:
            sma50 = float(np.mean(closes[-50:]))
            sma200 = float(np.mean(closes[-200:]))
            sma50_above_200 = sma50 > sma200

        state = TrendState(sma5_above_20=(sma5 > sma20), sma50_above_200=sma50_above_200)
        self._trend_states[(symbol.upper(), timeframe)] = state
        return state

    def _is_higher_timeframe_uptrend(self, symbol: str) -> bool:
        """Check whether 1d or 1h higher timeframe is currently in an uptrend."""
        sym = symbol.upper()
        for htf in ("1d", "1h"):
            state = self._trend_states.get((sym, htf))
            if state is not None and state.is_uptrend:
                return True
        return False

    def _compute_volume_confirmation(self, candles: List[Candle]) -> Tuple[float, bool]:
        """Compute volume_ratio = curr_vol / mean(prev_20_vols) safely."""
        if len(candles) < 21:
            return 0.0, False
        prev_20 = np.array([c.volume for c in candles[-21:-1]], dtype=float)
        mean_vol = float(np.mean(prev_20))
        if mean_vol <= 0.0:
            return 0.0, False
        curr_vol = float(candles[-1].volume)
        ratio = round(curr_vol / mean_vol, 4)
        return ratio, bool(ratio >= self.volume_threshold)

    def evaluate(
        self,
        symbol: str,
        timeframe: str,
        candles: List[Candle],
        fundamental_score: Optional[float] = None,
        mode: str = "REPLAY",
    ) -> List[SignalEvent]:
        """Evaluate the latest candle close for fresh SMA crossovers and confluence."""
        sym = symbol.upper()
        if len(candles) < 21:
            # Update partial trend state if >= 20 candles, otherwise skip safely
            self.update_trend_state(sym, timeframe, candles)
            return []

        closes = np.array([c.close for c in candles], dtype=float)
        curr_candle = candles[-1]

        # 5 / 20 SMA
        prev_sma5 = float(np.mean(closes[-6:-1]))
        curr_sma5 = float(np.mean(closes[-5:]))
        prev_sma20 = float(np.mean(closes[-21:-1]))
        curr_sma20 = float(np.mean(closes[-20:]))

        detected_types: List[str] = []
        if prev_sma5 <= prev_sma20 and curr_sma5 > curr_sma20:
            detected_types.append(SIGNAL_BULLISH_5_20)
        elif prev_sma5 >= prev_sma20 and curr_sma5 < curr_sma20:
            detected_types.append(SIGNAL_BEARISH_5_20)

        # 50 / 200 SMA (requires >= 201 candles for prev and curr)
        sma50_above_200: Optional[bool] = None
        if len(closes) >= 201:
            prev_sma50 = float(np.mean(closes[-51:-1]))
            curr_sma50 = float(np.mean(closes[-50:]))
            prev_sma200 = float(np.mean(closes[-201:-1]))
            curr_sma200 = float(np.mean(closes[-200:]))
            sma50_above_200 = curr_sma50 > curr_sma200

            if prev_sma50 <= prev_sma200 and curr_sma50 > curr_sma200:
                detected_types.append(SIGNAL_GOLDEN_CROSS)
            elif prev_sma50 >= prev_sma200 and curr_sma50 < curr_sma200:
                detected_types.append(SIGNAL_DEATH_CROSS)
        elif len(closes) >= 200:
            curr_sma50 = float(np.mean(closes[-50:]))
            curr_sma200 = float(np.mean(closes[-200:]))
            sma50_above_200 = curr_sma50 > curr_sma200

        # Update trend state for this (symbol, timeframe)
        self._trend_states[(sym, timeframe)] = TrendState(
            sma5_above_20=(curr_sma5 > curr_sma20),
            sma50_above_200=sma50_above_200,
        )

        if not detected_types:
            return []

        vol_ratio, vol_confirmed = self._compute_volume_confirmation(candles)
        htf_uptrend = self._is_higher_timeframe_uptrend(sym)

        events: List[SignalEvent] = []
        for sig_type in detected_types:
            if sig_type in BULLISH_SIGNALS:
                if (
                    fundamental_score is not None
                    and fundamental_score >= self.confluence_min_score
                    and htf_uptrend
                ):
                    confluence = "HIGH_CONFLUENCE"
                else:
                    confluence = "STANDARD"
            else:
                confluence = "BEARISH_EXIT"

            events.append(
                SignalEvent(
                    symbol=sym,
                    timeframe=timeframe,
                    signal_type=sig_type,
                    trigger_price=round(float(curr_candle.close), 2),
                    volume_ratio=vol_ratio,
                    volume_confirmed=vol_confirmed,
                    fundamental_score=round(float(fundamental_score), 2) if fundamental_score is not None else None,
                    confluence_tag=confluence,
                    timestamp=curr_candle.timestamp,
                    mode=mode,
                )
            )

        return events
