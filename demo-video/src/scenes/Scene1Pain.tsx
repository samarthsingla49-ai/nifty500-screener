import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { interFont, monoFont } from "../fonts";

const BG_TICKERS = [
  { symbol: "RELIANCE", x: 140, y: 170, delay: 0 },
  { symbol: "TCS", x: 1520, y: 210, delay: 12 },
  { symbol: "HDFCBANK", x: 210, y: 810, delay: 6 },
  { symbol: "BAJAJ-AUTO", x: 1420, y: 830, delay: 18 },
];

export const Scene1Pain: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const line1Spring = spring({ frame: frame - 6, fps, config: { damping: 18, stiffness: 130 } });
  const line2Spring = spring({ frame: frame - 38, fps, config: { damping: 18, stiffness: 130 } });

  const fadeOut = interpolate(frame, [104, 120], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{ fontFamily: interFont, opacity: fadeOut }}
      className="relative flex h-full w-full items-center justify-center bg-[#09090B] overflow-hidden"
    >
      {/* Subtle dimmed background ticker pulses */}
      {BG_TICKERS.map((t) => {
        const pulse = interpolate(
          Math.sin(((frame + t.delay) / 22) * Math.PI),
          [-1, 1],
          [0.08, 0.22]
        );
        return (
          <div
            key={t.symbol}
            style={{
              left: t.x,
              top: t.y,
              opacity: pulse,
              fontFamily: monoFont,
            }}
            className="absolute rounded-lg border border-[#27272A] bg-[#121216] px-5 py-2.5 text-2xl font-semibold tracking-wider text-zinc-300"
          >
            {t.symbol}
          </div>
        );
      })}

      {/* Center-aligned two-beat typography */}
      <div className="z-10 flex max-w-[1360px] flex-col items-center px-12 text-center">
        <div
          style={{
            opacity: line1Spring,
            transform: `translateY(${interpolate(line1Spring, [0, 1], [32, 0])}px)`,
          }}
          className="text-[76px] font-extrabold leading-[1.1] tracking-tight text-white"
        >
          500 Nifty stocks.{" "}
          <span className="text-[#10B981]">4 timeframes.</span>
        </div>

        <div
          style={{
            opacity: line2Spring,
            transform: `translateY(${interpolate(line2Spring, [0, 1], [32, 0])}px)`,
          }}
          className="mt-7 text-[52px] font-medium leading-[1.25] tracking-tight text-zinc-400"
        >
          Zero time for candlestick charts or annual reports.
        </div>
      </div>
    </div>
  );
};
