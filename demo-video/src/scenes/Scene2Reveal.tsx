import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { interFont, monoFont } from "../fonts";

export const Scene2Reveal: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const logoSpring = spring({ frame: frame - 4, fps, config: { damping: 16, stiffness: 140 } });
  const pillSpring = spring({ frame: frame - 24, fps, config: { damping: 18, stiffness: 130 } });
  const tagSpring = spring({ frame: frame - 42, fps, config: { damping: 18, stiffness: 120 } });

  const fadeOut = interpolate(frame, [104, 120], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const pulseScale = interpolate(Math.sin((frame / 10) * Math.PI), [-1, 1], [0.92, 1.15]);

  return (
    <div
      style={{ fontFamily: interFont, opacity: fadeOut }}
      className="flex h-full w-full flex-col items-center justify-center bg-[#09090B] px-12"
    >
      {/* Logo Badge: N5 + NIFTY.500 */}
      <div
        style={{
          opacity: logoSpring,
          transform: `scale(${interpolate(logoSpring, [0, 1], [0.85, 1])})`,
        }}
        className="flex items-center gap-6"
      >
        <div
          style={{ fontFamily: monoFont }}
          className="flex h-24 w-24 items-center justify-center rounded-2xl bg-white text-[42px] font-extrabold tracking-tighter text-[#09090B]"
        >
          N5
        </div>
        <div className="text-[84px] font-extrabold tracking-tight text-white">
          NIFTY<span className="font-normal text-zinc-500">.500</span>
        </div>
      </div>

      {/* Live Indicator Pill */}
      <div
        style={{
          opacity: pillSpring,
          transform: `translateY(${interpolate(pillSpring, [0, 1], [20, 0])}px)`,
        }}
        className="mt-9 flex items-center gap-3.5 rounded-full border border-[#27272A] bg-[#121216] px-7 py-3"
      >
        <span
          style={{ transform: `scale(${pulseScale})` }}
          className="inline-block h-3.5 w-3.5 rounded-full bg-[#10B981]"
        />
        <span style={{ fontFamily: monoFont }} className="text-[26px] font-medium text-zinc-100">
          Connected to Upstox — Live
        </span>
      </div>

      {/* Tagline */}
      <div
        style={{
          opacity: tagSpring,
          transform: `translateY(${interpolate(tagSpring, [0, 1], [24, 0])}px)`,
        }}
        className="mt-10 text-[46px] font-semibold tracking-tight text-zinc-300"
      >
        What to buy <span className="text-zinc-500">+</span> When to buy.{" "}
        <span className="text-[#10B981]">Automated.</span>
      </div>
    </div>
  );
};
