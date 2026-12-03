import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { interFont, monoFont } from "../fonts";

const SIGNALS = [
  {
    symbol: "IGIL",
    name: "International Gemological Institute",
    tf: "15m",
    signal: "5/20 Bullish",
    bullish: true,
    vol: "2.10x vol",
    fund: "93.8",
    confluence: "High Confluence",
    highConf: true,
    delay: 52,
  },
  {
    symbol: "HDFCBANK",
    name: "HDFC Bank Ltd.",
    tf: "1h",
    signal: "50/200 Golden Cross",
    bullish: true,
    vol: "1.90x vol",
    fund: "86.4",
    confluence: "High Confluence",
    highConf: true,
    delay: 82,
  },
  {
    symbol: "LODHA",
    name: "Lodha Developers Ltd.",
    tf: "5m",
    signal: "50/200 Death Cross",
    bullish: false,
    vol: "1.88x vol",
    fund: "94.1",
    confluence: "Bearish Exit",
    highConf: false,
    delay: 112,
  },
];

export const Scene3WhenToBuy: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardSpring = spring({ frame, fps, config: { damping: 20, stiffness: 120 } });
  const toggleOn = frame >= 28;
  const toggleProgress = spring({ frame: frame - 28, fps, config: { damping: 16, stiffness: 160 } });

  const zoom = interpolate(frame, [40, 200], [0.97, 1.02], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const fadeOut = interpolate(frame, [224, 240], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{ fontFamily: interFont, opacity: fadeOut }}
      className="flex h-full w-full flex-col items-center justify-between bg-[#09090B] px-16 py-12"
    >
      {/* Top Section Label */}
      <div className="flex w-full max-w-[1640px] items-center justify-between">
        <div className="flex items-center gap-4">
          <span
            style={{ fontFamily: monoFont }}
            className="rounded-md border border-[#27272A] bg-[#121216] px-4 py-1.5 text-xl font-semibold text-[#10B981]"
          >
            WHEN TO BUY
          </span>
          <span className="text-3xl font-bold tracking-tight text-white">
            Live Multi-Timeframe Signal Feed
          </span>
        </div>

        <div className="flex items-center gap-2.5 rounded-full border border-[#27272A] bg-[#121216] px-5 py-2 text-xl text-zinc-300">
          <span className="h-2.5 w-2.5 rounded-full bg-[#10B981]" />
          <span style={{ fontFamily: monoFont }}>LIVE · 500 Stocks</span>
        </div>
      </div>

      {/* Main Dashboard Mockup */}
      <div
        style={{
          opacity: cardSpring,
          transform: `scale(${zoom}) translateY(${interpolate(cardSpring, [0, 1], [30, 0])}px)`,
        }}
        className="w-full max-w-[1640px] rounded-2xl border border-[#27272A] bg-[#121216] p-8 shadow-2xl"
      >
        {/* Filter Pills & Volume Confirmed Toggle */}
        <div className="mb-7 flex items-center justify-between">
          <div className="flex items-center gap-2 rounded-xl border border-[#27272A] bg-[#09090B] p-1.5">
            {["All Signals", "High Confluence", "5m", "15m", "1h", "1d"].map((pill, i) => (
              <div
                key={pill}
                style={{ fontFamily: i >= 2 ? monoFont : interFont }}
                className={`rounded-lg px-5 py-2 text-xl font-medium ${
                  i === 0 ? "bg-[#27272A] text-white" : "text-zinc-400"
                }`}
              >
                {pill}
              </div>
            ))}
          </div>

          {/* Volume Confirmed Toggle flipping ON */}
          <div
            className={`flex items-center gap-4 rounded-xl border px-5 py-2.5 ${
              toggleOn
                ? "border-[#10B981]/50 bg-[#10B981]/10"
                : "border-[#27272A] bg-[#09090B]"
            }`}
          >
            <div className="relative h-7 w-13 rounded-full bg-[#27272A] p-1">
              <div
                style={{
                  transform: `translateX(${interpolate(toggleProgress, [0, 1], [0, 22])}px)`,
                  backgroundColor: toggleOn ? "#10B981" : "#71717A",
                }}
                className="h-5 w-5 rounded-full"
              />
            </div>
            <span
              style={{ fontFamily: monoFont }}
              className={`text-xl font-semibold ${toggleOn ? "text-[#10B981]" : "text-zinc-400"}`}
            >
              Volume Confirmed ≥ 1.5x
            </span>
          </div>
        </div>

        {/* Table Header */}
        <div className="grid grid-cols-12 border-b border-[#27272A] px-5 pb-4 text-lg font-medium uppercase tracking-wider text-zinc-500">
          <div className="col-span-3">Stock</div>
          <div className="col-span-1 text-center">TF</div>
          <div className="col-span-3">Signal</div>
          <div className="col-span-2 text-right">Volume</div>
          <div className="col-span-1 text-right">Fund.</div>
          <div className="col-span-2 text-right">Confluence</div>
        </div>

        {/* 3 Signal Rows */}
        <div className="divide-y divide-[#27272A]">
          {SIGNALS.map((row) => {
            const rowSpring = spring({
              frame: frame - row.delay,
              fps,
              config: { damping: 17, stiffness: 135 },
            });
            return (
              <div
                key={`${row.symbol}-${row.tf}`}
                style={{
                  opacity: rowSpring,
                  transform: `translateY(${interpolate(rowSpring, [0, 1], [-24, 0])}px)`,
                }}
                className="grid grid-cols-12 items-center px-5 py-6"
              >
                <div className="col-span-3 flex items-center gap-4">
                  <div
                    style={{ fontFamily: monoFont }}
                    className="flex h-12 w-12 items-center justify-center rounded-full border border-[#27272A] bg-[#18181C] text-lg font-bold text-white"
                  >
                    {row.symbol.slice(0, 2)}
                  </div>
                  <div>
                    <div style={{ fontFamily: monoFont }} className="text-2xl font-bold text-white">
                      {row.symbol}
                    </div>
                    <div className="text-base text-zinc-500">{row.name}</div>
                  </div>
                </div>

                <div className="col-span-1 text-center">
                  <span
                    style={{ fontFamily: monoFont }}
                    className="rounded-md bg-[#18181C] border border-[#27272A] px-3 py-1.5 text-xl font-semibold text-zinc-200"
                  >
                    {row.tf}
                  </span>
                </div>

                <div className="col-span-3 flex items-center gap-3">
                  <span
                    className={`h-3 w-3 rounded-full ${
                      row.bullish ? "bg-[#10B981]" : "bg-[#F43F5E]"
                    }`}
                  />
                  <span
                    className={`text-2xl font-semibold ${
                      row.bullish ? "text-zinc-100" : "text-[#F43F5E]"
                    }`}
                  >
                    {row.signal}
                  </span>
                </div>

                <div
                  style={{ fontFamily: monoFont, fontVariantNumeric: "tabular-nums" }}
                  className="col-span-2 text-right text-2xl font-semibold text-[#10B981]"
                >
                  {row.vol}
                </div>

                <div
                  style={{ fontFamily: monoFont, fontVariantNumeric: "tabular-nums" }}
                  className="col-span-1 text-right text-2xl font-bold text-white"
                >
                  {row.fund}
                </div>

                <div className="col-span-2 text-right">
                  {row.highConf ? (
                    <span className="inline-block rounded-lg border border-[#10B981]/30 bg-[#10B981]/15 px-4 py-1.5 text-lg font-semibold text-[#10B981]">
                      {row.confluence}
                    </span>
                  ) : (
                    <span className="inline-block rounded-lg border border-[#F43F5E]/30 bg-[#F43F5E]/15 px-4 py-1.5 text-lg font-semibold text-[#F43F5E]">
                      {row.confluence}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom Caption */}
      <div className="text-center text-3xl font-medium tracking-tight text-zinc-300">
        Real-time 5/20 &amp; 50/200 SMA crossovers —{" "}
        <span className="text-white font-semibold">confirmed by volume.</span>
      </div>
    </div>
  );
};
