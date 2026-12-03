import { ArrowUpDown, Building2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import type { FundamentalSummary } from '../types'

interface FundamentalScreenerTabProps {
  stocks: FundamentalSummary[]
  minScore: number
  searchQuery: string
  loading: boolean
  onSelectSymbol: (symbol: string) => void
}

type SortField = 'total_score' | 'roe' | 'roce' | 'revenue_growth' | 'debt_to_equity' | 'pe_ratio'

function fmtPct(val: number | null): string {
  return val === null ? 'N/A' : `${val.toFixed(1)}%`
}

function fmtMult(val: number | null): string {
  return val === null ? 'N/A' : `${val.toFixed(2)}x`
}

export function FundamentalScreenerTab({
  stocks,
  minScore,
  searchQuery,
  loading,
  onSelectSymbol,
}: FundamentalScreenerTabProps) {
  const [sectorFilter, setSectorFilter] = useState<string>('ALL')
  const [sortBy, setSortBy] = useState<SortField>('total_score')
  const [sortAsc, setSortAsc] = useState(false)

  const sectors = useMemo(() => {
    const set = new Set<string>()
    for (const s of stocks) {
      if (s.industry) set.add(s.industry)
    }
    return ['ALL', ...Array.from(set).sort()]
  }, [stocks])

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    const list = stocks.filter((s) => {
      if (sectorFilter !== 'ALL' && s.industry !== sectorFilter) return false
      if (minScore > 0 && s.total_score < minScore) return false
      if (q && !s.symbol.toLowerCase().includes(q) && !s.company_name.toLowerCase().includes(q)) {
        return false
      }
      return true
    })

    return [...list].sort((a, b) => {
      const av = a[sortBy]
      const bv = b[sortBy]
      if (av === null && bv === null) return 0
      if (av === null) return 1
      if (bv === null) return -1
      return sortAsc ? av - bv : bv - av
    })
  }, [stocks, sectorFilter, minScore, searchQuery, sortBy, sortAsc])

  function toggleSort(field: SortField) {
    if (sortBy === field) {
      setSortAsc(!sortAsc)
    } else {
      setSortBy(field)
      setSortAsc(field === 'debt_to_equity' || field === 'pe_ratio')
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs">
          <span className="text-zinc-500">Sector</span>
          <select
            value={sectorFilter}
            onChange={(e) => setSectorFilter(e.target.value)}
            className="rounded-lg border border-white/[0.06] bg-[#121215] px-3 py-1.5 text-xs text-zinc-200 focus:border-zinc-600 focus:outline-none"
          >
            {sectors.map((sec) => (
              <option key={sec} value={sec}>
                {sec === 'ALL' ? 'All Sectors' : sec}
              </option>
            ))}
          </select>
        </div>

        <div className="text-xs text-zinc-500 tabular-nums">
          Showing <span className="font-medium text-zinc-200">{filtered.length}</span> of{' '}
          {stocks.length} constituents
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-white/[0.06] bg-[#0e0e11]">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-white/[0.06] text-[11px] font-medium text-zinc-500">
              <th className="px-4 py-3">Stock</th>
              <th className="px-3 py-3">Pillars</th>
              {(
                [
                  ['total_score', 'Score'],
                  ['roe', 'ROE'],
                  ['roce', 'ROCE'],
                  ['revenue_growth', 'Rev Gr'],
                  ['debt_to_equity', 'D/E'],
                  ['pe_ratio', 'P/E'],
                ] as [SortField, string][]
              ).map(([field, label]) => (
                <th
                  key={field}
                  onClick={() => toggleSort(field)}
                  className="cursor-pointer px-3 py-3 text-right hover:text-zinc-200"
                >
                  <span className="inline-flex items-center gap-1">
                    {label}
                    <ArrowUpDown className="h-3 w-3 opacity-50" />
                  </span>
                </th>
              ))}
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.05]">
            {loading ? (
              <tr>
                <td colSpan={9} className="px-4 py-12 text-center text-zinc-500">
                  Loading Nifty 500 fundamentals...
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={9} className="px-4 py-12 text-center text-zinc-500">
                  No stocks match the selected filters.
                </td>
              </tr>
            ) : (
              filtered.map((s) => (
                <tr
                  key={s.symbol}
                  onClick={() => onSelectSymbol(s.symbol)}
                  className="cursor-pointer transition hover:bg-[#141418]"
                >
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-3">
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/[0.08] bg-[#18181c] font-mono text-xs font-semibold text-zinc-200">
                        {s.symbol.slice(0, 2)}
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-semibold text-white">{s.symbol}</span>
                          {s.is_financial_sector && (
                            <span className="inline-flex items-center gap-0.5 rounded bg-sky-500/10 border border-sky-500/20 px-1.5 py-0.5 text-[10px] font-medium text-sky-300">
                              <Building2 className="h-2.5 w-2.5" />
                              FIN
                            </span>
                          )}
                        </div>
                        <div className="max-w-[220px] truncate text-[11px] text-zinc-500">
                          {s.company_name} · {s.industry ?? '—'}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="px-3 py-3.5 font-mono text-[11px]">
                    <span className={s.profitability_pass ? 'text-emerald-400' : 'text-zinc-600'}>
                      P
                    </span>
                    <span className={s.growth_pass ? 'text-emerald-400' : 'text-zinc-600'}>
                      G
                    </span>
                    <span className={s.balance_sheet_pass ? 'text-emerald-400' : 'text-zinc-600'}>
                      B
                    </span>
                    <span className={s.valuation_pass ? 'text-emerald-400' : 'text-zinc-600'}>
                      V
                    </span>
                  </td>
                  <td className="px-3 py-3.5 text-right font-mono font-semibold tabular-nums">
                    <span
                      className={
                        s.total_score >= 80
                          ? 'text-emerald-400'
                          : s.total_score >= 60
                            ? 'text-amber-300'
                            : 'text-rose-400'
                      }
                    >
                      {s.total_score.toFixed(1)}
                    </span>
                  </td>
                  <td className="px-3 py-3.5 text-right font-mono text-zinc-200 tabular-nums">
                    {fmtPct(s.roe)}
                  </td>
                  <td className="px-3 py-3.5 text-right font-mono text-zinc-200 tabular-nums">
                    {fmtPct(s.roce)}
                  </td>
                  <td className="px-3 py-3.5 text-right font-mono text-zinc-200 tabular-nums">
                    {fmtPct(s.revenue_growth)}
                  </td>
                  <td className="px-3 py-3.5 text-right font-mono text-zinc-400 tabular-nums">
                    {fmtMult(s.debt_to_equity)}
                  </td>
                  <td className="px-3 py-3.5 text-right font-mono text-zinc-400 tabular-nums">
                    {fmtMult(s.pe_ratio)}
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation()
                        onSelectSymbol(s.symbol)
                      }}
                      className="rounded-md bg-white px-3 py-1.5 text-xs font-semibold text-[#0a0a0c] transition hover:bg-zinc-200 cursor-pointer"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
