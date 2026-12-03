"""Generate 5 synced AI voiceover MP3 clips for the 30-second NIFTY.500 demo video."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Tuple

import edge_tts

ROOT_DIR = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT_DIR / "public" / "audio"

VOICE = "en-US-AndrewNeural"

# (filename, max_duration_seconds, script_text)
SCENES: Tuple[Tuple[str, float, str], ...] = (
    (
        "scene1.mp3",
        3.6,
        "500 Nifty stocks, 4 timeframes, zero time for endless charts.",
    ),
    (
        "scene2.mp3",
        3.6,
        "Meet Nifty 500 — what to buy and when to buy, fully automated.",
    ),
    (
        "scene3.mp3",
        7.5,
        "Track real-time 5-20 and 50-200 moving average crossovers across every timeframe, filtered by live volume spikes.",
    ),
    (
        "scene4.mp3",
        6.5,
        "Inspect five years of fundamentals scored out of 100 — with automatic sector-aware rules for banks and financials.",
    ),
    (
        "scene5.mp3",
        6.5,
        "High-confluence signals, live Upstox streaming, and instant replay mode. Built for live markets.",
    ),
)


def find_ffprobe() -> str:
    """Locate ffprobe on PATH or inside Remotion's bundled compositor."""
    on_path = shutil.which("ffprobe")
    if on_path:
        return on_path
    bundled = ROOT_DIR / "node_modules" / "@remotion" / "compositor-win32-x64-msvc" / "ffprobe.exe"
    if bundled.exists():
        return str(bundled)
    # Fallback glob in case platform suffix differs
    matches = list((ROOT_DIR / "node_modules" / "@remotion").glob("compositor-*/ffprobe*"))
    if matches:
        return str(matches[0])
    raise FileNotFoundError("ffprobe not found on PATH or in Remotion compositor.")


def measure_duration_seconds(ffprobe_bin: str, audio_path: Path) -> float:
    """Return exact audio duration in seconds using ffprobe."""
    out = subprocess.check_output(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        text=True,
    )
    return float(out.strip())


async def synthesize_clip(text: str, out_path: Path, rate: str) -> None:
    communicate = edge_tts.Communicate(text=text, voice=VOICE, rate=rate)
    await communicate.save(str(out_path))


async def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    ffprobe_bin = find_ffprobe()

    rates_to_try = ["+5%", "+12%", "+20%", "+28%"]
    durations: Dict[str, Tuple[float, float, str]] = {}

    for filename, max_dur, text in SCENES:
        out_path = AUDIO_DIR / filename
        chosen_rate = rates_to_try[0]
        dur = 0.0
        for rate in rates_to_try:
            await synthesize_clip(text, out_path, rate=rate)
            dur = measure_duration_seconds(ffprobe_bin, out_path)
            chosen_rate = rate
            if dur <= max_dur:
                break
        durations[filename] = (dur, max_dur, chosen_rate)
        print(f"{filename:10s} | duration={dur:.2f}s / max={max_dur:.2f}s | rate={chosen_rate}")


if __name__ == "__main__":
    asyncio.run(main())
