import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { interFont, monoFont } from "../fonts";

export const Scene5Outro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Phase 1 (frames 0..95): 3 metric cards counting up
  const metricsOpacity = interpolate(frame, [85, 105], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const c1 = spring({ frame: frame - 4, fps, config: { damping: 18, stiffness: 130 } });
  const c2 = spring({ frame: frame - 14, fps, config: { damping: 18, stiffness: 130 } });
  const c3 = spring({ frame: frame - 24, fps, config: { damping: 18, stiffness: 130 } });

  const stocksCount = Math.round(
    interpolate(frame, [6, 55], [0, 500], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
  );
  const tfCount = Math.round(
    interpolate(frame, [14, 50], [0, 4], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
  );

  // Phase 2 (frames 102..210): Final Outro Card (holds last 1.5s+ cleanly for thumbnail)
  const outroSpring = spring({ frame: frame - 102, fps, config: { damping: 18, stiffness: 120 } });

  return (
    <div
      style={{ fontFamily: interFont }}
      className="relative flex h-full w-full items-center justify-center bg-[#09090B] px-16"
    >
      {/* Phase 1: 3 Metric Cards */}
      {frame < 108 && (
        <div
          style={{ opacity: metricsOpacity }}
          className="grid w-full max-w-[1560px] grid-cols-3 gap-8"
        >
          <div
            style={{
              opacity: c1,
              transform: `translateY(${interpolate(c1, [0, 1], [30, 0])}px)`,
            }}
            className="rounded-2xl border border-[#27272A] bg-[#121216] p-12 text-center"
          >
            <div
              style={{ fontFamily: monoFont, fontVariantNumeric: "tabular-nums" }}
              className="text-[96px] font-extrabold leading-none text-white"
            >
              {stocksCount}
            </div>
            <div className="mt-5 text-3xl font-medium text-zinc-400">Stocks Tracked</div>
          </div>

          <div
            style={{
              opacity: c2,
              transform: `translateY(${interpolate(c2, [0, 1], [30, 0])}px)`,
            }}
            className="rounded-2xl border border-[#27272A] bg-[#121216] p-12 text-center"
          >
            <div
              style={{ fontFamily: monoFont, fontVariantNumeric: "tabular-nums" }}
              className="text-[96px] font-extrabold leading-none text-[#10B981]"
            >
              {tfCount}
            </div>
            <div className="mt-5 text-3xl font-medium text-zinc-400">Live Timeframes</div>
          </div>

          <div
            style={{
              opacity: c3,
              transform: `translateY(${interpolate(c3, [0, 1], [30, 0])}px)`,
            }}
            className="rounded-2xl border border-[#27272A] bg-[#121216] p-12 text-center"
          >
            <div
              style={{ fontFamily: monoFont }}
              className="text-[54px] font-extrabold leading-[96px] text-white"
            >
              LIVE + REPLAY
            </div>
            <div className="mt-5 text-3xl font-medium text-zinc-400">Feed Modes</div>
          </div>
        </div>
      )}

      {/* Phase 2: Final Outro Card */}
      {frame >= 100 && (
        <div
          style={{
            opacity: outroSpring,
            transform: `scale(${interpolate(outroSpring, [0, 1], [0.94, 1])})`,
          }}
          className="flex flex-col items-center text-center"
        >
          <div className="flex items-center gap-6">
            <div
              style={{ fontFamily: monoFont }}
              className="flex h-24 w-24 items-center justify-center rounded-2xl bg-white text-[42px] font-extrabold tracking-tighter text-[#09090B]"
            >
              N5
            </div>
            <div className="text-[86px] font-extrabold tracking-tight text-white">
              NIFTY<span className="font-normal text-zinc-500">.500</span>
            </div>
          </div>

          <div
            style={{ fontFamily: monoFont }}
            className="mt-9 rounded-full border border-[#27272A] bg-[#121216] px-8 py-3.5 text-[28px] font-medium text-[#10B981]"
          >
            FastAPI · React · Upstox V3 WebSocket
          </div>

          <div className="mt-8 text-[44px] font-semibold tracking-tight text-zinc-300">
            Built for live markets.{" "}
            <span className="text-white">Zero chart clutter.</span>
          </div>
        </div>
      )}
    </div>
  );
};
