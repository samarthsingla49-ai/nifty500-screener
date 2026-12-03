import { Activity, AlertTriangle, Radio, Search, SlidersHorizontal } from 'lucide-react'
import type { FeedMode } from '../types'
import type { WsConnectionState } from '../hooks/useLiveSocket'

interface ControlBarProps {
  wsState: WsConnectionState
  activeMode: FeedMode
  running: boolean
  trackedStocks: number
  upstoxConfigured: boolean
  fallbackReason: string | null
  volumeThreshold: number
  minScore: number
  searchQuery: string
  replaySpeed: number
  switchingMode: boolean
  onModeChange: (mode: FeedMode, speed?: number, volumeThreshold?: number) => void
  onVolumeThresholdChange: (val: number) => void
  onMinScoreChange: (val: number) => void
  onSearchChange: (val: string) => void
  onReplaySpeedChange: (speed: number) => void
}

const MODES: FeedMode[] = ['REPLAY', 'POLLING', 'LIVE']

export function ControlBar({
  wsState,
  activeMode,
  running,
  trackedStocks,
  upstoxConfigured,
  fallbackReason,
  volumeThreshold,
  minScore,
  searchQuery,
  replaySpeed,
  switchingMode,
  onModeChange,
  onVolumeThresholdChange,
  onMinScoreChange,
  onSearchChange,
  onReplaySpeedChange,
}: ControlBarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/95 backdrop-blur">
      <div className="mx-auto max-w-[1440px] px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Brand + Live Status Pill */}
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <Activity className="h-5 w-5 text-emerald-400" />
              <span className="text-base font-semibold tracking-tight text-slate-100">
                Nifty 500 Screener
              </span>
            </div>

            <div className="flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-xs font-medium">
              <span
                className={`inline-block h-2 w-2 rounded-full ${
                  wsState === 'Connected' ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
                }`}
              />
              <span className={wsState === 'Connected' ? 'text-emerald-300' : 'text-amber-300'}>
                {wsState}
              </span>
              <span className="text-slate-600">|</span>
              <Radio className="h-3.5 w-3.5 text-slate-400" />
              <span className="font-mono text-slate-200">{activeMode}</span>
              <span className="text-slate-500 tabular-nums">
                ({running ? 'Active' : 'Idle'} · {trackedStocks} stocks)
              </span>
            </div>
          </div>

          {/* Mode Switcher & Replay Speed */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center rounded-lg border border-slate-800 bg-slate-900 p-0.5">
              {MODES.map((m) => {
                const isActive = activeMode === m
                const title =
                  m === 'LIVE' && !upstoxConfigured
                    ? 'UPSTOX_ACCESS_TOKEN not set in .env — will fall back automatically'
                    : `Switch feed to ${m}`
                return (
                  <button
                    key={m}
                    type="button"
                    disabled={switchingMode}
                    title={title}
                    onClick={() => onModeChange(m)}
                    className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                      isActive
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                        : 'text-slate-400 hover:text-slate-200'
                    } ${switchingMode ? 'opacity-50 cursor-wait' : 'cursor-pointer'}`}
                  >
                    {m}
                  </button>
                )
              })}
            </div>

            {activeMode === 'REPLAY' && (
              <div className="flex items-center gap-1.5 text-xs text-slate-400">
                <span>Speed:</span>
                <select
                  value={replaySpeed}
                  onChange={(e) => {
                    const spd = Number(e.target.value)
                    onReplaySpeedChange(spd)
                    onModeChange('REPLAY', spd, volumeThreshold)
                  }}
                  className="rounded-md border border-slate-800 bg-slate-900 px-2 py-1 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
                >
                  <option value={10}>10x</option>
                  <option value={25}>25x</option>
                  <option value={50}>50x</option>
                </select>
              </div>
            )}
          </div>
        </div>

        {/* Filter & Threshold Controls Row */}
        <div className="mt-3 flex flex-wrap items-center gap-4 border-t border-slate-800/80 pt-3">
          {/* Search */}
          <div className="relative min-w-[220px] flex-1 max-w-xs">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search symbol or company..."
              className="w-full rounded-lg border border-slate-800 bg-slate-900 py-1.5 pl-8 pr-3 text-xs text-slate-200 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          {/* Volume Multiplier Slider */}
          <div className="flex items-center gap-2 text-xs text-slate-300">
            <SlidersHorizontal className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-slate-400">Vol Multiplier:</span>
            <input
              type="range"
              min={1.2}
              max={3.0}
              step={0.1}
              value={volumeThreshold}
              onChange={(e) => onVolumeThresholdChange(Number(e.target.value))}
              onMouseUp={(e) =>
                onModeChange(activeMode, replaySpeed, Number((e.target as HTMLInputElement).value))
              }
              onTouchEnd={(e) =>
                onModeChange(activeMode, replaySpeed, Number((e.target as HTMLInputElement).value))
              }
              className="w-24 accent-emerald-400"
            />
            <span className="w-10 font-mono font-semibold text-emerald-300 tabular-nums">
              {volumeThreshold.toFixed(1)}x
            </span>
          </div>

          {/* Min Fundamental Score Slider */}
          <div className="flex items-center gap-2 text-xs text-slate-300">
            <span className="text-slate-400">Min Score:</span>
            <input
              type="range"
              min={0}
              max={90}
              step={5}
              value={minScore}
              onChange={(e) => onMinScoreChange(Number(e.target.value))}
              className="w-24 accent-amber-400"
            />
            <span className="w-8 font-mono font-semibold text-amber-300 tabular-nums">
              {minScore}
            </span>
          </div>

          {/* Fallback Warning Tooltip/Banner */}
          {fallbackReason && (
            <div className="ml-auto flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs text-amber-300">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              <span>{fallbackReason}</span>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
