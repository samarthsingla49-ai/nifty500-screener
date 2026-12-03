import { AlertTriangle, Search } from 'lucide-react'
import type { WsConnectionState } from '../hooks/useLiveSocket'
import type { FeedMode } from '../types'

interface TopBarProps {
  wsState: WsConnectionState
  activeMode: FeedMode
  upstoxConfigured: boolean
  fallbackReason: string | null
  statusMessage: string | null
  replaySpeed: number
  searchQuery: string
  switchingMode: boolean
  onModeChange: (mode: FeedMode, speed?: number) => void
  onReplaySpeedChange: (speed: number) => void
  onSearchChange: (q: string) => void
}

const MODES: FeedMode[] = ['REPLAY', 'POLLING', 'LIVE']

export function TopBar({
  wsState,
  activeMode,
  upstoxConfigured,
  fallbackReason,
  statusMessage,
  replaySpeed,
  searchQuery,
  switchingMode,
  onModeChange,
  onReplaySpeedChange,
  onSearchChange,
}: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-4 border-b border-white/[0.06] bg-[#0a0a0c]/95 px-5 backdrop-blur">
      {/* Left: Mode Switcher Segmented Control */}
      <div className="flex items-center gap-3">
        <div className="inline-flex items-center rounded-lg border border-white/[0.06] bg-[#121215] p-0.5">
          {MODES.map((m) => {
            const active = activeMode === m
            const title =
              m === 'LIVE' && !upstoxConfigured
                ? 'UPSTOX_ACCESS_TOKEN not set in .env — falls back automatically'
                : `Switch feed to ${m}`
            return (
              <button
                key={m}
                type="button"
                disabled={switchingMode}
                title={title}
                onClick={() => onModeChange(m)}
                className={`rounded-md px-3 py-1 text-xs font-medium transition ${
                  active
                    ? 'bg-white text-[#0a0a0c] font-semibold'
                    : 'text-zinc-400 hover:text-zinc-200'
                } ${switchingMode ? 'opacity-50 cursor-wait' : 'cursor-pointer'}`}
              >
                {m}
              </button>
            )
          })}
        </div>

        {activeMode === 'REPLAY' && (
          <select
            value={replaySpeed}
            onChange={(e) => {
              const spd = Number(e.target.value)
              onReplaySpeedChange(spd)
              onModeChange('REPLAY', spd)
            }}
            className="rounded-lg border border-white/[0.06] bg-[#121215] px-2.5 py-1 text-xs text-zinc-300 focus:border-zinc-600 focus:outline-none"
          >
            <option value={10}>10x speed</option>
            <option value={25}>25x speed</option>
            <option value={50}>50x speed</option>
          </select>
        )}

        {fallbackReason && (
          <div className="hidden md:flex items-center gap-1.5 rounded-md border border-amber-500/25 bg-amber-500/10 px-2.5 py-1 text-[11px] text-amber-300">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            <span className="max-w-[260px] truncate" title={fallbackReason}>
              {fallbackReason}
            </span>
          </div>
        )}
      </div>

      {/* Right: Search & Live Pill */}
      <div className="flex items-center gap-3">
        <div className="relative w-52 sm:w-64">
          <Search className="pointer-events-none absolute left-3 top-2 h-3.5 w-3.5 text-zinc-500" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search symbol or name..."
            className="w-full rounded-lg border border-white/[0.06] bg-[#121215] py-1.5 pl-8 pr-3 text-xs text-zinc-200 placeholder-zinc-500 focus:border-zinc-600 focus:outline-none"
          />
        </div>

        <div className="hidden sm:flex items-center gap-2 rounded-lg border border-white/[0.06] bg-[#121215] px-2.5 py-1.5 text-xs">
          <span
            className={`h-2 w-2 rounded-full ${
              wsState === 'Connected' ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
          />
          <span className="text-zinc-300 font-medium">
            {statusMessage && activeMode === 'LIVE' ? statusMessage : wsState}
          </span>
        </div>
      </div>
    </header>
  )
}
