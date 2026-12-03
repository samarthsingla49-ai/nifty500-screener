import { API_URL } from './config'
import type {
  FundamentalDetailResponse,
  FundamentalSummary,
  HealthResponse,
  ModeSwitchRequest,
  ModeSwitchResponse,
  SignalRecord,
} from './types'

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export function getHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>('/api/health')
}

export function getFundamentals(params?: {
  sector?: string
  min_score?: number
  search?: string
  sort_by?: string
  limit?: number
}): Promise<FundamentalSummary[]> {
  const qs = new URLSearchParams()
  if (params?.sector) qs.set('sector', params.sector)
  if (params?.min_score !== undefined && params.min_score > 0) {
    qs.set('min_score', String(params.min_score))
  }
  if (params?.search) qs.set('search', params.search)
  if (params?.sort_by) qs.set('sort_by', params.sort_by)
  if (params?.limit) qs.set('limit', String(params.limit))
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return fetchJson<FundamentalSummary[]>(`/api/fundamentals${suffix}`)
}

export function getFundamentalDetail(symbol: string): Promise<FundamentalDetailResponse> {
  return fetchJson<FundamentalDetailResponse>(`/api/fundamentals/${encodeURIComponent(symbol)}`)
}

export function getSignals(params?: {
  timeframe?: string
  signal_type?: string
  min_fundamental_score?: number
  volume_confirmed?: boolean
  confluence_only?: boolean
  limit?: number
}): Promise<SignalRecord[]> {
  const qs = new URLSearchParams()
  if (params?.timeframe) qs.set('timeframe', params.timeframe)
  if (params?.signal_type) qs.set('signal_type', params.signal_type)
  if (params?.min_fundamental_score !== undefined && params.min_fundamental_score > 0) {
    qs.set('min_fundamental_score', String(params.min_fundamental_score))
  }
  if (params?.volume_confirmed !== undefined) {
    qs.set('volume_confirmed', String(params.volume_confirmed))
  }
  if (params?.confluence_only) qs.set('confluence_only', 'true')
  if (params?.limit) qs.set('limit', String(params.limit))
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return fetchJson<SignalRecord[]>(`/api/signals${suffix}`)
}

export function switchFeedMode(body: ModeSwitchRequest): Promise<ModeSwitchResponse> {
  return fetchJson<ModeSwitchResponse>('/api/mode', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}
