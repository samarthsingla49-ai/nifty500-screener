"""Generate a clean 30-second warm ambient synth pad WAV for background music."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT_DIR / "public" / "audio" / "bgm.wav"

SAMPLE_RATE = 44100
DURATION_S = 30.0


def generate_ambient_bgm() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    num_samples = int(SAMPLE_RATE * DURATION_S)
    t = np.linspace(0.0, DURATION_S, num_samples, endpoint=False)

    # Warm minimal SaaS ambient chord progression (7.5s per chord):
    # Cm9 -> Abmaj7 -> Ebadd9 -> Bb6
    chords = [
        [130.81, 196.00, 233.08, 293.66],  # Cm9 (C3, G3, Bb3, D4)
        [103.83, 155.56, 196.00, 246.94],  # Abmaj7 (Ab2, Eb3, G3, C4->B3 warm)
        [155.56, 233.08, 293.66, 349.23],  # Ebadd9 (Eb3, Bb3, D4, F4)
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7 (Bb2, F3, A3, D4)
    ]

    chord_len = DURATION_S / len(chords)
    left = np.zeros(num_samples, dtype=np.float64)
    right = np.zeros(num_samples, dtype=np.float64)

    for idx, freqs in enumerate(chords):
        start_s = idx * chord_len
        end_s = (idx + 1) * chord_len
        # Soft cosine envelope per chord with smooth overlap
        env = np.zeros(num_samples, dtype=np.float64)
        fade = 1.2
        mask = (t >= max(0.0, start_s - 0.4)) & (t <= min(DURATION_S, end_s + 0.4))
        local_t = t[mask] - start_s
        local_env = np.ones_like(local_t)

        in_mask = local_t < fade
        local_env[in_mask] = 0.5 * (1.0 - np.cos(np.pi * np.clip((local_t[in_mask] + 0.4) / (fade + 0.4), 0.0, 1.0)))

        out_mask = local_t > (chord_len - fade)
        local_env[out_mask] = 0.5 * (1.0 + np.cos(np.pi * np.clip((local_t[out_mask] - (chord_len - fade)) / (fade + 0.4), 0.0, 1.0)))

        env[mask] = local_env

        chord_l = np.zeros(num_samples, dtype=np.float64)
        chord_r = np.zeros(num_samples, dtype=np.float64)
        for f_idx, freq in enumerate(freqs):
            # Subtle stereo detune for lush pad without harshness
            detune = 0.35 if f_idx % 2 == 0 else -0.35
            amp = 0.18 if f_idx == 0 else 0.11
            chord_l += amp * np.sin(2.0 * np.pi * (freq - detune) * t)
            chord_r += amp * np.sin(2.0 * np.pi * (freq + detune) * t)
            # Gentle 2nd harmonic warmth
            chord_l += (amp * 0.18) * np.sin(2.0 * np.pi * (freq * 2.0) * t)
            chord_r += (amp * 0.18) * np.sin(2.0 * np.pi * (freq * 2.0) * t)

        left += env * chord_l
        right += env * chord_r

    # Gentle overall breath modulation
    lfo = 0.88 + 0.12 * np.sin(2.0 * np.pi * 0.15 * t)
    left *= lfo
    right *= lfo

    # Normalize safely to -6 dBFS
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    scale = (0.5 * 32767.0) / peak
    pcm_l = np.clip(left * scale, -32767, 32767).astype(np.int16)
    pcm_r = np.clip(right * scale, -32767, 32767).astype(np.int16)

    stereo = np.empty(num_samples * 2, dtype=np.int16)
    stereo[0::2] = pcm_l
    stereo[1::2] = pcm_r

    with wave.open(str(OUT_PATH), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(stereo.tobytes())

    print(f"Generated ambient BGM: {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    generate_ambient_bgm()
