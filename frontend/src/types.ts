export type FeedMode = 'REPLAY' | 'POLLING' | 'LIVE'

export interface HealthResponse {
  status: string
  mode: FeedMode
  running: boolean
  tracked_stocks: number
  upstox_configured: boolean
  last_tick_at: string | null
  fallback_reason: string | null
  status_message?: string | null
}

export interface FundamentalSummary {
  symbol: string
  company_name: string
  industry: string | null
  isin: string | null
  is_financial_sector: boolean
  total_score: number
  profitability_score: number
  growth_score: number
  balance_sheet_score: number
  valuation_score: number
  profitability_pass: boolean
  growth_pass: boolean
  balance_sheet_pass: boolean
  valuation_pass: boolean
  roe: number | null
  roce: number | null
  revenue_growth: number | null
  eps_growth: number | null
  debt_to_equity: number | null
  pe_ratio: number | null
}

export interface FundamentalDetailResponse extends FundamentalSummary {
  yf_sector: string | null
  yf_industry: string | null
  operating_margin: number | null
  net_margin: number | null
  margin_consistency: number | null
  interest_coverage: number | null
  free_cash_flow: number | null
  peg_ratio: number | null
  promoter_holding: number | null
  institutional_holding: number | null
  market_cap: number | null
  missing_metrics_count: number
  scored_at: string | null
}

export interface SignalRecord {
  id: number
  symbol: string
  timeframe: string
  signal_type: string
  trigger_price: number
  volume_ratio: number
  volume_confirmed: boolean
  fundamental_score: number | null
  confluence_tag: string
  timestamp: string
  mode: string
  created_at?: string
}

export interface ModeSwitchRequest {
  mode: FeedMode
  volume_threshold?: number
  replay_speed?: number
  stock_limit?: number
}

export interface ModeSwitchResponse {
  requested_mode: FeedMode
  active_mode: FeedMode
  running: boolean
  volume_threshold: number
  upstox_configured: boolean
  fallback_reason: string | null
}

export type WsMessage =
  | {
      type: 'connected'
      data: { mode: FeedMode; running: boolean; tracked_stocks: number }
    }
  | {
      type: 'heartbeat'
      data: { mode: FeedMode; running: boolean; tracked_stocks: number; timestamp: string }
    }
  | {
      type: 'signal'
      data: SignalRecord
    }
