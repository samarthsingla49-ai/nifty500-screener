import { ShieldCheck, SlidersHorizontal, Sparkles } from 'lucide-react'
import type { FundamentalSummary, SignalRecord } from '../types'

interface RightRailProps {
  signals: SignalRecord[]
  fundamentals: FundamentalSummary[]
  volumeThreshold: number
  minScore: number
  onVolumeThresholdChange: (val: number) => void
  onCommitVolumeThreshold: (val: number) => void
  onMinScoreChange: (val: number) => void
  onSelectSymbol: (symbol: string) => void
}

export function RightRail({
  signals,
  fundamentals,
  volumeThreshold,
  minScore,
  onVolumeThresholdChange,
  onCommitVolumeThreshold,
  onMinScoreChange,
  onSelectSymbol,
}: RightRailProps) {
  const highConfluenceCount = signals.filter((s) => s.confluence_tag === 'HIGH_CONFLUENCE').length
  const volumeConfirmedCount = signals.filter((s) => s.volume_confirmed).length
  const topStock = fundamentals[0]

  return (
    <aside className="hidden xl:flex xl:w-[276px] xl:shrink-0 xl:flex-col xl:gap-4 border-l border-white/[0.06] bg-[#0a0a0c] p-4">
      {/* Card 1: Confluence & Signal Radar (mirrors top-right card in reference) */}
      <div className="rounded-xl border border-white/[0.06] bg-[#121215] p-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 border border-emerald-500/20">
          <Sparkles className="h-4 w-4 text-emerald-400" />
        </div>
        <h3 className="mt-3 text-sm font-semibold text-white">Confluence Radar</h3>
        <p className="mt-1 text-xs leading-relaxed text-zinc-400">
          Multi-timeframe crossovers aligned with Fundamental Score ≥ 70.
        </p>

        <div className="mt-4 grid grid-cols-2 gap-2">
          <div className="rounded-lg bg-[#18181c] p-2.5">
            <div className="text-[11px] text-zinc-500">High Conf.</div>
            <div className="mt-0.5 font-mono text-base font-semibold text-white tabular-nums">
              {highConfluenceCount}
            </div>
          </div>
          <div className="rounded-lg bg-[#18181c] p-2.5">
            <div className="text-[11px] text-zinc-500">Vol Spikes</div>
            <div className="mt-0.5 font-mono text-base font-semibold text-emerald-400 tabular-nums">
              {volumeConfirmedCount}
            </div>
          </div>
        </div>
      </div>

      {/* Card 2: Threshold Controls (mirrors middle-right analytics card) */}
      <div className="rounded-xl border border-white/[0.06] bg-[#121215] p-4">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-zinc-400" />
          <h3 className="text-sm font-semibold text-white">Signal Thresholds</h3>
        </div>

        <div className="mt-4 space-y-4">
          <div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-zinc-400">Volume Multiplier</span>
              <span className="font-mono font-semibold text-white tabular-nums">
                {volumeThreshold.toFixed(1)}x
              </span>
            </div>
            <input
              type="range"
              min={1.2}
              max={3.0}
              step={0.1}
              value={volumeThreshold}
              onChange={(e) => onVolumeThresholdChange(Number(e.target.value))}
              onMouseUp={(e) => onCommitVolumeThreshold(Number((e.target as HTMLInputElement).value))}
              onTouchEnd={(e) => onCommitVolumeThreshold(Number((e.target as HTMLInputElement).value))}
              className="mt-2 w-full accent-white cursor-pointer"
            />
          </div>

          <div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-zinc-400">Min Fundamental Score</span>
              <span className="font-mono font-semibold text-white tabular-nums">{minScore}</span>
            </div>
            <input
              type="range"
              min={0}
              max={90}
              step={5}
              value={minScore}
              onChange={(e) => onMinScoreChange(Number(e.target.value))}
              className="mt-2 w-full accent-white cursor-pointer"
            />
          </div>
        </div>
      </div>

      {/* Card 3: Top Fundamental Leader */}
      {topStock && (
        <div className="mt-auto rounded-xl border border-white/[0.06] bg-[#121215] p-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
              Top Rated
            </span>
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <span className="font-mono text-sm font-semibold text-white">{topStock.symbol}</span>
            <span className="font-mono text-sm font-semibold text-emerald-400 tabular-nums">
              {topStock.total_score.toFixed(1)}
            </span>
          </div>
          <p className="mt-0.5 truncate text-xs text-zinc-500">{topStock.company_name}</p>
          <button
            type="button"
            onClick={() => onSelectSymbol(topStock.symbol)}
            className="mt-3 w-full rounded-lg border border-white/[0.08] bg-[#18181c] py-1.5 text-xs font-medium text-zinc-200 transition hover:bg-white hover:text-[#0a0a0c] cursor-pointer"
          >
            Inspect 4 Pillars
          </button>
        </div>
      )}
    </aside>
  )
}
