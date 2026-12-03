import React from "react";
import { CheckCircle2, Landmark } from "lucide-react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { interFont, monoFont } from "../fonts";

const PILLARS = [
  {
    num: "01",
    title: "Profitability",
    sub: "ROE, ROCE, 5-Yr Margins",
    pts: "24.2 / 31",
    delay: 42,
  },
  {
    num: "02",
    title: "Revenue & EPS Growth",
    sub: "5-Yr CAGR & Quarterly Earnings",
    pts: "28.5 / 31",
    delay: 64,
  },
  {
    num: "03",
    title: "Balance Sheet & FCF",
    sub: "Auto-adjusted for Banks/NBFCs",
    pts: "7.5 / 7.5",
    delay: 86,
  },
  {
    num: "04",
    title: "Valuation & Institutional Ownership",
    sub: "P/E, PEG, Promoter & FII/DII",
    pts: "26.2 / 30.5",
    delay: 108,
  },
];

export const Scene4WhatToBuy: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const drawerSpring = spring({ frame, fps, config: { damping: 20, stiffness: 120 } });
  const scoreProgress = interpolate(frame, [18, 82], [0, 86.4], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const fadeOut = interpolate(frame, [194, 210], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const radius = 56;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - scoreProgress / 100);

  return (
    <div
      style={{ fontFamily: interFont, opacity: fadeOut }}
      className="flex h-full w-full flex-col justify-between bg-[#09090B] px-16 py-12"
    >
      <div className="flex flex-1 items-center justify-between gap-12">
        {/* Left Context Column */}
        <div className="flex max-w-[660px] flex-col">
          <span
            style={{ fontFamily: monoFont }}
            className="w-fit rounded-md border border-[#27272A] bg-[#121216] px-4 py-1.5 text-xl font-semibold text-[#10B981]"
          >
            WHAT TO BUY
          </span>
          <h2 className="mt-6 text-[58px] font-extrabold leading-[1.12] tracking-tight text-white">
            0–100 Fundamental Engine.
          </h2>
          <p className="mt-5 text-[28px] leading-relaxed text-zinc-400">
            Every Nifty 500 stock is scored across 4 financial pillars—with automatic sector rules
            for Banks &amp; NBFCs.
          </p>

          <div className="mt-10 rounded-xl border border-[#27272A] bg-[#121216] p-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div
                  style={{ fontFamily: monoFont }}
                  className="flex h-12 w-12 items-center justify-center rounded-full border border-[#27272A] bg-[#18181C] text-lg font-bold text-white"
                >
                  HD
                </div>
                <div>
                  <div style={{ fontFamily: monoFont }} className="text-2xl font-bold text-white">
                    HDFCBANK
                  </div>
                  <div className="text-base text-zinc-500">HDFC Bank Ltd. · Financial Services</div>
                </div>
              </div>
              <span
                style={{ fontFamily: monoFont }}
                className="rounded-lg border border-[#10B981]/30 bg-[#10B981]/15 px-4 py-1.5 text-xl font-bold text-[#10B981]"
              >
                86.4
              </span>
            </div>
          </div>
        </div>

        {/* Right-Hand Fundamental Drill-Down Drawer */}
        <div
          style={{
            opacity: drawerSpring,
            transform: `translateX(${interpolate(drawerSpring, [0, 1], [140, 0])}px)`,
          }}
          className="w-[880px] rounded-2xl border border-[#27272A] bg-[#121216] p-8 shadow-2xl"
        >
          {/* Drawer Header with Score Ring */}
          <div className="flex items-center justify-between border-b border-[#27272A] pb-6">
            <div>
              <div className="flex items-center gap-3">
                <span style={{ fontFamily: monoFont }} className="text-4xl font-extrabold text-white">
                  HDFCBANK
                </span>
                <span className="inline-flex items-center gap-2 rounded-lg border border-sky-500/30 bg-sky-500/10 px-3.5 py-1.5 text-lg font-semibold text-sky-300">
                  <Landmark className="h-5 w-5" />
                  Bank Sector-Aware Scoring
                </span>
              </div>
              <div className="mt-2 text-xl text-zinc-400">
                HDFC Bank Ltd. · Financial Services
              </div>
            </div>

            {/* Animated SVG Score Ring */}
            <div className="relative flex h-32 w-32 items-center justify-center">
              <svg className="h-32 w-32 -rotate-90" viewBox="0 0 132 132">
                <circle
                  cx="66"
                  cy="66"
                  r={radius}
                  fill="none"
                  stroke="#27272A"
                  strokeWidth="10"
                />
                <circle
                  cx="66"
                  cy="66"
                  r={radius}
                  fill="none"
                  stroke="#10B981"
                  strokeWidth="10"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={dashOffset}
                />
              </svg>
              <div
                style={{ fontFamily: monoFont, fontVariantNumeric: "tabular-nums" }}
                className="absolute text-3xl font-extrabold text-white"
              >
                {scoreProgress.toFixed(1)}
              </div>
            </div>
          </div>

          {/* 4 Pillars */}
          <div className="mt-6 space-y-3.5">
            {PILLARS.map((p) => {
              const pSpring = spring({
                frame: frame - p.delay,
                fps,
                config: { damping: 18, stiffness: 140 },
              });
              return (
                <div
                  key={p.num}
                  style={{
                    opacity: pSpring,
                    transform: `translateY(${interpolate(pSpring, [0, 1], [18, 0])}px)`,
                  }}
                  className="flex items-center justify-between rounded-xl border border-[#27272A] bg-[#09090B] px-5 py-4"
                >
                  <div className="flex items-center gap-4">
                    <span style={{ fontFamily: monoFont }} className="text-lg font-bold text-zinc-500">
                      {p.num}
                    </span>
                    <div>
                      <div className="text-2xl font-semibold text-white">{p.title}</div>
                      <div className="text-base text-zinc-400">{p.sub}</div>
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    <span
                      style={{ fontFamily: monoFont, fontVariantNumeric: "tabular-nums" }}
                      className="text-xl font-semibold text-zinc-300"
                    >
                      {p.pts}
                    </span>
                    <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#10B981]/30 bg-[#10B981]/15 px-3.5 py-1 text-lg font-semibold text-[#10B981]">
                      <CheckCircle2 className="h-5 w-5" />
                      PASS
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Bottom Caption */}
      <div className="text-center text-3xl font-medium tracking-tight text-zinc-300">
        5-year financial health scored{" "}
        <span className="text-white font-semibold">0–100 across all 500 stocks.</span>
      </div>
    </div>
  );
};
