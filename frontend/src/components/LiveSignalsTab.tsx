import { CheckCircle2, ChevronRight, Sparkles, Volume2, XCircle } from 'lucide-react'
import { Fragment, useEffect, useMemo, useState } from 'react'
import type { FundamentalSummary, SignalRecord } from '../types'

interface LiveSignalsTabProps {
  signals: SignalRecord[]
  fundamentalsBySymbol: Map<string, FundamentalSummary>
  flashedIds: Set<number>
  minScore: number
  searchQuery: string
  loading: boolean
  forceHighConfluence?: boolean
  onSelectSymbol: (symbol: string) => void
}

type SubFilter = 'ALL' | 'HIGH_CONFLUENCE' | '5m' | '15m' | '1h' | '1d'

const PILLS: { key: SubFilter; label: string }[] = [
  { key: 'ALL', label: 'All Signals' },
  { key: 'HIGH_CONFLUENCE', label: 'High Confluence' },
  { key: '5m', label: '5m' },
  { key: '15m', label: '15m' },
  { key: '1h', label: '1h' },
  { key: '1d', label: '1d' },
]

function signalLabel(signalType: string): { label: string; bullish: boolean } {
  switch (signalType) {
    case 'BULLISH_5_20':
      return { label: '5/20 Bullish', bullish: true }
    case 'GOLDEN_CROSS_50_200':
      return { label: '50/200 Golden Cross', bullish: true }
    case 'BEARISH_5_20':
      return { label: '5/20 Bearish Exit', bullish: false }
    case 'DEATH_CROSS_50_200':
      return { label: '50/200 Death Cross', bullish: false }
    default:
      return { label: signalType, bullish: true }
  }
}

function formatTs(ts: string): string {
  const d = new Date(ts)
  if (Number.isNaN(d.getTime())) return ts
  return d.toLocaleString('en-IN', {
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

export function LiveSignalsTab({
  signals,
  fundamentalsBySymbol,
  flashedIds,
  minScore,
  searchQuery,
  loading,
  forceHighConfluence = false,
  onSelectSymbol,
}: LiveSignalsTabProps) {
  const [subFilter, setSubFilter] = useState<SubFilter>(
    forceHighConfluence ? 'HIGH_CONFLUENCE' : 'ALL'
  )
  const [volumeConfirmedOnly, setVolumeConfirmedOnly] = useState(false)
  const [expandedKey, setExpandedKey] = useState<string | null>(null)

  useEffect(() => {
    setSubFilter(forceHighConfluence ? 'HIGH_CONFLUENCE' : 'ALL')
  }, [forceHighConfluence])

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return signals.filter((sig) => {
      if (subFilter === 'HIGH_CONFLUENCE' && sig.confluence_tag !== 'HIGH_CONFLUENCE') return false
      if (['5m', '15m', '1h', '1d'].includes(subFilter) && sig.timeframe !== subFilter) return false
      if (volumeConfirmedOnly && !sig.volume_confirmed) return false
      if (minScore > 0 && (sig.fundamental_score === null || sig.fundamental_score < minScore)) {
        return false
      }
      if (q) {
        const meta = fundamentalsBySymbol.get(sig.symbol)
        const nameMatch = meta?.company_name.toLowerCase().includes(q) ?? false
        if (!sig.symbol.toLowerCase().includes(q) && !nameMatch) return false
      }
      return true
    })
  }, [signals, subFilter, volumeConfirmedOnly, minScore, searchQuery, fundamentalsBySymbol])

  return (
    <div className="space-y-4">
      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-white/[0.06] bg-[#121215] p-1">
          {PILLS.map((pill) => {
            const active = subFilter === pill.key
            return (
              <button
                key={pill.key}
                type="button"
                onClick={() => setSubFilter(pill.key)}
                className={`rounded-md px-3 py-1 text-xs font-medium transition cursor-pointer ${
                  active ? 'bg-[#222228] text-white' : 'text-zinc-400 hover:text-zinc-200'
                }`}
              >
                {pill.key === 'HIGH_CONFLUENCE' && (
                  <Sparkles className="mr-1 inline h-3 w-3 text-emerald-400" />
                )}
                {pill.label}
              </button>
            )
          })}
        </div>

        <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/[0.06] bg-[#121215] px-3 py-1.5 text-xs text-zinc-300 hover:border-white/[0.12]">
          <input
            type="checkbox"
            checked={volumeConfirmedOnly}
            onChange={(e) => setVolumeConfirmedOnly(e.target.checked)}
            className="accent-white"
          />
          <Volume2 className="h-3.5 w-3.5 text-zinc-400" />
          <span>Volume Confirmed</span>
        </label>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-xl border border-white/[0.06] bg-[#0e0e11]">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-white/[0.06] text-[11px] font-medium text-zinc-500">
              <th className="px-4 py-3">Stock</th>
              <th className="px-3 py-3">Signal</th>
              <th className="px-3 py-3">Trigger / Time</th>
              <th className="px-3 py-3">Volume / Fund. Score</th>
              <th className="px-3 py-3">Confluence</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.05]">
            {loading ? (
              <tr>
                <td colSpan={6} className="px-4 py-12 text-center text-zinc-500">
                  Loading crossover signals...
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-12 text-center text-zinc-500">
                  No signals match your current filters.
                </td>
              </tr>
            ) : (
              filtered.map((sig) => {
                const rowKey = `${sig.id}-${sig.timestamp}`
                const isExpanded = expandedKey === rowKey
                const stockMeta = fundamentalsBySymbol.get(sig.symbol)
                const sigMeta = signalLabel(sig.signal_type)
                const isFlashed = flashedIds.has(sig.id)

                return (
                  <Fragment key={rowKey}>
                    <tr
                      onClick={() => setExpandedKey(isExpanded ? null : rowKey)}
                      className={`cursor-pointer transition hover:bg-[#141418] ${
                        isExpanded ? 'bg-[#141418]' : ''
                      } ${isFlashed ? 'animate-signal-flash' : ''}`}
                    >
                      {/* Stock Avatar + Name */}
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-3">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-[#18181c] font-mono text-xs font-semibold text-zinc-200">
                            {sig.symbol.slice(0, 2)}
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="font-mono font-semibold text-white">
                                {sig.symbol}
                              </span>
                              <span className="rounded bg-[#1c1c22] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                                {sig.timeframe}
                              </span>
                            </div>
                            <div className="max-w-[200px] truncate text-[11px] text-zinc-500">
                              {stockMeta?.company_name ?? 'Nifty 500'} ·{' '}
                              {stockMeta?.industry ?? 'Equity'}
                            </div>
                          </div>
                        </div>
                      </td>

                      {/* Signal */}
                      <td className="px-3 py-3.5">
                        <div className="flex items-center gap-2">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              sigMeta.bullish ? 'bg-emerald-400' : 'bg-rose-400'
                            }`}
                          />
                          <span
                            className={`font-medium ${
                              sigMeta.bullish ? 'text-zinc-100' : 'text-rose-300'
                            }`}
                          >
                            {sigMeta.label}
                          </span>
                        </div>
                      </td>

                      {/* Trigger Price & Timestamp */}
                      <td className="px-3 py-3.5 tabular-nums">
                        <div className="font-mono font-semibold text-white">
                          ₹
                          {sig.trigger_price.toLocaleString('en-IN', {
                            minimumFractionDigits: 2,
                            maximumFractionDigits: 2,
                          })}
                        </div>
                        <div className="font-mono text-[11px] text-zinc-500">
                          {formatTs(sig.timestamp)}
                        </div>
                      </td>

                      {/* Volume & Fundamental Score */}
                      <td className="px-3 py-3.5 tabular-nums">
                        <div
                          className={`font-mono text-xs ${
                            sig.volume_confirmed ? 'text-emerald-400 font-medium' : 'text-zinc-400'
                          }`}
                        >
                          {sig.volume_ratio.toFixed(2)}x vol
                        </div>
                        <div className="text-[11px] text-zinc-500">
                          Fund:{' '}
                          <span
                            className={`font-mono font-medium ${
                              sig.fundamental_score !== null && sig.fundamental_score >= 80
                                ? 'text-emerald-400'
                                : sig.fundamental_score !== null && sig.fundamental_score >= 60
                                  ? 'text-amber-300'
                                  : 'text-zinc-400'
                            }`}
                          >
                            {sig.fundamental_score !== null
                              ? sig.fundamental_score.toFixed(1)
                              : 'N/A'}
                          </span>
                        </div>
                      </td>

                      {/* Confluence */}
                      <td className="px-3 py-3.5">
                        {sig.confluence_tag === 'HIGH_CONFLUENCE' ? (
                          <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
                            High Confluence
                          </span>
                        ) : (
                          <span className="text-[11px] text-zinc-500">{sig.confluence_tag}</span>
                        )}
                      </td>

                      {/* Action Button (Crisp White Pill like reference) */}
                      <td className="px-4 py-3.5 text-right">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation()
                            onSelectSymbol(sig.symbol)
                          }}
                          className="rounded-md bg-white px-3 py-1.5 text-xs font-semibold text-[#0a0a0c] transition hover:bg-zinc-200 cursor-pointer"
                        >
                          Inspect
                        </button>
                      </td>
                    </tr>

                    {/* Inline Expandable Detail Card (matching reference video 00:01-00:06) */}
                    {isExpanded && stockMeta && (
                      <tr className="bg-[#121215]">
                        <td colSpan={6} className="px-5 py-4">
                          <div className="rounded-xl border border-white/[0.06] bg-[#0e0e11] p-4">
                            {/* Pillar Verification Pills */}
                            <div className="flex flex-wrap items-center gap-3 border-b border-white/[0.06] pb-3">
                              <PillarBadge label="Profitability" pass={stockMeta.profitability_pass} />
                              <PillarBadge label="Growth" pass={stockMeta.growth_pass} />
                              <PillarBadge label="Balance Sheet" pass={stockMeta.balance_sheet_pass} />
                              <PillarBadge label="Valuation" pass={stockMeta.valuation_pass} />
                              {stockMeta.is_financial_sector && (
                                <span className="ml-auto rounded-md bg-sky-500/10 border border-sky-500/20 px-2 py-0.5 text-[11px] text-sky-300">
                                  Financial Sector Rules
                                </span>
                              )}
                            </div>

                            <div className="mt-3 grid gap-4 sm:grid-cols-2">
                              {/* Left: 4-Pillar Score Summary */}
                              <div className="space-y-1.5 text-xs">
                                <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
                                  4-Pillar Breakdown
                                </div>
                                <div className="flex justify-between text-zinc-400">
                                  <span>Profitability</span>
                                  <span className="font-mono text-zinc-200 tabular-nums">
                                    {stockMeta.profitability_score.toFixed(1)} pts
                                  </span>
                                </div>
                                <div className="flex justify-between text-zinc-400">
                                  <span>Revenue & EPS Growth</span>
                                  <span className="font-mono text-zinc-200 tabular-nums">
                                    {stockMeta.growth_score.toFixed(1)} pts
                                  </span>
                                </div>
                                <div className="flex justify-between text-zinc-400">
                                  <span>Balance Sheet & FCF</span>
                                  <span className="font-mono text-zinc-200 tabular-nums">
                                    {stockMeta.balance_sheet_score.toFixed(1)} pts
                                  </span>
                                </div>
                                <div className="flex justify-between text-zinc-400">
                                  <span>Valuation & Ownership</span>
                                  <span className="font-mono text-zinc-200 tabular-nums">
                                    {stockMeta.valuation_score.toFixed(1)} pts
                                  </span>
                                </div>
                              </div>

                              {/* Right: Key Ratios + Drawer CTA */}
                              <div className="flex flex-col justify-between rounded-lg border border-white/[0.06] bg-[#141418] p-3">
                                <div className="grid grid-cols-3 gap-2 text-xs tabular-nums">
                                  <div>
                                    <div className="text-[11px] text-zinc-500">ROE</div>
                                    <div className="font-mono font-semibold text-white">
                                      {stockMeta.roe !== null ? `${stockMeta.roe.toFixed(1)}%` : 'N/A'}
                                    </div>
                                  </div>
                                  <div>
                                    <div className="text-[11px] text-zinc-500">Rev Gr</div>
                                    <div className="font-mono font-semibold text-white">
                                      {stockMeta.revenue_growth !== null
                                        ? `${stockMeta.revenue_growth.toFixed(1)}%`
                                        : 'N/A'}
                                    </div>
                                  </div>
                                  <div>
                                    <div className="text-[11px] text-zinc-500">P/E</div>
                                    <div className="font-mono font-semibold text-white">
                                      {stockMeta.pe_ratio !== null
                                        ? `${stockMeta.pe_ratio.toFixed(1)}x`
                                        : 'N/A'}
                                    </div>
                                  </div>
                                </div>

                                <button
                                  type="button"
                                  onClick={() => onSelectSymbol(sig.symbol)}
                                  className="mt-3 flex w-full items-center justify-center gap-1 rounded-md bg-white py-1.5 text-xs font-semibold text-[#0a0a0c] transition hover:bg-zinc-200 cursor-pointer"
                                >
                                  Open Full 4-Pillar Drawer
                                  <ChevronRight className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                )
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function PillarBadge({ label, pass }: { label: string; pass: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1 text-xs font-medium ${
        pass ? 'text-zinc-200' : 'text-zinc-500'
      }`}
    >
      {label}
      {pass ? (
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
      ) : (
        <XCircle className="h-3.5 w-3.5 text-zinc-600" />
      )}
    </span>
  )
}
