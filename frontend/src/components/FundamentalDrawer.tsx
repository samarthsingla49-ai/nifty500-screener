import { Building2, CheckCircle2, Info, MinusCircle, X, XCircle } from 'lucide-react'
import type { FundamentalDetailResponse } from '../types'

interface FundamentalDrawerProps {
  detail: FundamentalDetailResponse | null
  loading: boolean
  error: string | null
  onClose: () => void
}

type MetricStatus = 'Pass' | 'Partial' | 'Fail' | 'N/A' | 'Exempt'

function StatusPill({ status }: { status: MetricStatus }) {
  if (status === 'Pass') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 text-[11px] font-medium text-emerald-400">
        <CheckCircle2 className="h-3 w-3" /> Pass
      </span>
    )
  }
  if (status === 'Partial') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/10 border border-amber-500/20 px-2 py-0.5 text-[11px] font-medium text-amber-300">
        <MinusCircle className="h-3 w-3" /> Partial
      </span>
    )
  }
  if (status === 'Fail') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-rose-500/10 border border-rose-500/20 px-2 py-0.5 text-[11px] font-medium text-rose-400">
        <XCircle className="h-3 w-3" /> Fail
      </span>
    )
  }
  if (status === 'Exempt') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-sky-500/10 border border-sky-500/20 px-2 py-0.5 text-[11px] font-medium text-sky-300">
        <Info className="h-3 w-3" /> Exempt (Fin)
      </span>
    )
  }
  return (
    <span className="inline-flex items-center rounded-md bg-[#18181c] px-2 py-0.5 text-[11px] text-zinc-500">
      N/A
    </span>
  )
}

function evalHigher(val: number | null, passMin: number, partialMin: number): MetricStatus {
  if (val === null) return 'N/A'
  if (val >= passMin) return 'Pass'
  if (val >= partialMin) return 'Partial'
  return 'Fail'
}

function evalLower(val: number | null, passMax: number, partialMax: number): MetricStatus {
  if (val === null || val <= 0) return 'N/A'
  if (val <= passMax) return 'Pass'
  if (val <= partialMax) return 'Partial'
  return 'Fail'
}

function fmtCurrencyCr(val: number | null): string {
  if (val === null) return 'N/A'
  const cr = val / 1e7
  return `₹${cr.toLocaleString('en-IN', { maximumFractionDigits: 0 })} Cr`
}

export function FundamentalDrawer({ detail, loading, error, onClose }: FundamentalDrawerProps) {
  if (!detail && !loading && !error) return null

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-xs"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="h-full w-full max-w-xl overflow-y-auto border-l border-white/[0.08] bg-[#0a0a0c] p-6 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4 border-b border-white/[0.06] pb-4">
          <div>
            {detail ? (
              <>
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.08] bg-[#18181c] font-mono text-xs font-semibold text-white">
                    {detail.symbol.slice(0, 2)}
                  </div>
                  <div>
                    <div className="flex items-center gap-2.5">
                      <h2 className="font-mono text-lg font-semibold text-white">{detail.symbol}</h2>
                      <span
                        className={`rounded-md border px-2 py-0.5 font-mono text-xs font-semibold tabular-nums ${
                          detail.total_score >= 80
                            ? 'border-emerald-500/25 bg-emerald-500/10 text-emerald-400'
                            : detail.total_score >= 60
                              ? 'border-amber-500/25 bg-amber-500/10 text-amber-300'
                              : 'border-rose-500/25 bg-rose-500/10 text-rose-400'
                        }`}
                      >
                        {detail.total_score.toFixed(1)} / 100
                      </span>
                    </div>
                    <p className="text-xs text-zinc-400">
                      {detail.company_name} · {detail.industry ?? 'N/A'}
                    </p>
                  </div>
                </div>
              </>
            ) : (
              <h2 className="text-base font-semibold text-zinc-200">Fundamental Drill-Down</h2>
            )}
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-white/[0.08] bg-[#121215] p-1.5 text-zinc-400 hover:text-white cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {loading && (
          <div className="py-16 text-center text-xs text-zinc-500">
            Loading 4-pillar fundamental breakdown...
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-lg border border-rose-500/25 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}
          </div>
        )}

        {detail && !loading && (
          <div className="mt-5 space-y-4">
            {detail.is_financial_sector && (
              <div className="flex items-start gap-2.5 rounded-xl border border-sky-500/20 bg-sky-500/10 p-3.5 text-xs text-sky-200">
                <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
                <div>
                  <span className="font-semibold text-white">
                    Banking / Financial Services Sector-Aware Scoring:
                  </span>{' '}
                  High Debt-to-Equity and Interest Coverage are exempted from penalties; weights are
                  redistributed to ROE, EPS growth, and Valuation.
                </div>
              </div>
            )}

            <PillarCard
              title="1. Profitability & Capital Efficiency"
              score={detail.profitability_score}
              passed={detail.profitability_pass}
              rows={[
                {
                  label: 'Return on Equity (ROE)',
                  value: detail.roe !== null ? `${detail.roe.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.roe, 15, 10),
                },
                {
                  label: 'ROCE / ROA Proxy',
                  value: detail.roce !== null ? `${detail.roce.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.roce, detail.is_financial_sector ? 1.5 : 15, 10),
                },
                {
                  label: 'Operating Margin',
                  value:
                    detail.operating_margin !== null ? `${detail.operating_margin.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.operating_margin, 15, 8),
                },
                {
                  label: 'Net Profit Margin',
                  value: detail.net_margin !== null ? `${detail.net_margin.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.net_margin, 10, 5),
                },
              ]}
            />

            <PillarCard
              title="2. Revenue & Earnings Growth"
              score={detail.growth_score}
              passed={detail.growth_pass}
              rows={[
                {
                  label: 'Revenue Growth / CAGR',
                  value:
                    detail.revenue_growth !== null ? `${detail.revenue_growth.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.revenue_growth, 12, 6),
                },
                {
                  label: 'EPS Growth',
                  value: detail.eps_growth !== null ? `${detail.eps_growth.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.eps_growth, 10, 0.1),
                },
              ]}
            />

            <PillarCard
              title="3. Balance Sheet & Cash Flow"
              score={detail.balance_sheet_score}
              passed={detail.balance_sheet_pass}
              rows={[
                {
                  label: 'Debt-to-Equity',
                  value:
                    detail.debt_to_equity !== null ? `${detail.debt_to_equity.toFixed(2)}x` : 'N/A',
                  status: detail.is_financial_sector
                    ? 'Exempt'
                    : detail.debt_to_equity === null
                      ? 'N/A'
                      : detail.debt_to_equity < 1.0
                        ? 'Pass'
                        : detail.debt_to_equity <= 1.5
                          ? 'Partial'
                          : 'Fail',
                },
                {
                  label: 'Interest Coverage',
                  value:
                    detail.interest_coverage !== null
                      ? `${detail.interest_coverage.toFixed(2)}x`
                      : 'N/A',
                  status: detail.is_financial_sector
                    ? 'Exempt'
                    : evalHigher(detail.interest_coverage, 3, 1.5),
                },
                {
                  label: 'Free Cash Flow (FCF)',
                  value: fmtCurrencyCr(detail.free_cash_flow),
                  status:
                    detail.free_cash_flow === null
                      ? 'N/A'
                      : detail.free_cash_flow > 0
                        ? 'Pass'
                        : 'Fail',
                },
              ]}
            />

            <PillarCard
              title="4. Valuation & Ownership"
              score={detail.valuation_score}
              passed={detail.valuation_pass}
              rows={[
                {
                  label: 'P/E Ratio',
                  value: detail.pe_ratio !== null ? `${detail.pe_ratio.toFixed(1)}x` : 'N/A',
                  status: evalLower(detail.pe_ratio, 30, 45),
                },
                {
                  label: 'PEG Ratio',
                  value: detail.peg_ratio !== null ? `${detail.peg_ratio.toFixed(2)}x` : 'N/A',
                  status: evalLower(detail.peg_ratio, 1.5, 2.5),
                },
                {
                  label: 'Promoter / Insider Holding',
                  value:
                    detail.promoter_holding !== null ? `${detail.promoter_holding.toFixed(1)}%` : 'N/A',
                  status: evalHigher(detail.promoter_holding, 35, 15),
                },
                {
                  label: 'Institutional Holding',
                  value:
                    detail.institutional_holding !== null
                      ? `${detail.institutional_holding.toFixed(1)}%`
                      : 'N/A',
                  status: evalHigher(detail.institutional_holding, 20, 10),
                },
              ]}
            />
          </div>
        )}
      </div>
    </div>
  )
}

function PillarCard({
  title,
  score,
  passed,
  rows,
}: {
  title: string
  score: number
  passed: boolean
  rows: { label: string; value: string; status: MetricStatus }[]
}) {
  return (
    <div className="rounded-xl border border-white/[0.06] bg-[#121215] p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-xs font-semibold text-zinc-200">{title}</h3>
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs font-medium text-zinc-400 tabular-nums">
            {score.toFixed(1)} pts
          </span>
          <StatusPill status={passed ? 'Pass' : 'Fail'} />
        </div>
      </div>

      <div className="divide-y divide-white/[0.05] text-xs">
        {rows.map((r) => (
          <div key={r.label} className="flex items-center justify-between py-2">
            <span className="text-zinc-400">{r.label}</span>
            <div className="flex items-center gap-3">
              <span className="font-mono font-medium text-white tabular-nums">{r.value}</span>
              <StatusPill status={r.status} />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
