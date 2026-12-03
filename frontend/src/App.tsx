import { useCallback, useEffect, useMemo, useState } from 'react'
import { getFundamentalDetail, getFundamentals, getHealth, getSignals, switchFeedMode } from './api'
import { FundamentalDrawer } from './components/FundamentalDrawer'
import { FundamentalScreenerTab } from './components/FundamentalScreenerTab'
import { LiveSignalsTab } from './components/LiveSignalsTab'
import { RightRail } from './components/RightRail'
import { Sidebar, type NavSection } from './components/Sidebar'
import { TopBar } from './components/TopBar'
import { useLiveSocket } from './hooks/useLiveSocket'
import type {
  FeedMode,
  FundamentalDetailResponse,
  FundamentalSummary,
  SignalRecord,
} from './types'

export default function App() {
  const [activeSection, setActiveSection] = useState<NavSection>('SIGNALS')
  const [activeMode, setActiveMode] = useState<FeedMode>('REPLAY')
  const [running, setRunning] = useState(false)
  const [trackedStocks, setTrackedStocks] = useState(0)
  const [upstoxConfigured, setUpstoxConfigured] = useState(false)
  const [fallbackReason, setFallbackReason] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [switchingMode, setSwitchingMode] = useState(false)

  const [volumeThreshold, setVolumeThreshold] = useState(1.5)
  const [minScore, setMinScore] = useState(0)
  const [searchQuery, setSearchQuery] = useState('')
  const [replaySpeed, setReplaySpeed] = useState(25)

  const [signals, setSignals] = useState<SignalRecord[]>([])
  const [flashedIds, setFlashedIds] = useState<Set<number>>(new Set())
  const [fundamentals, setFundamentals] = useState<FundamentalSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [drawerDetail, setDrawerDetail] = useState<FundamentalDetailResponse | null>(null)
  const [drawerLoading, setDrawerLoading] = useState(false)
  const [drawerError, setDrawerError] = useState<string | null>(null)

  const fundamentalsBySymbol = useMemo(() => {
    const map = new Map<string, FundamentalSummary>()
    for (const f of fundamentals) {
      map.set(f.symbol, f)
    }
    return map
  }, [fundamentals])

  const highConfluenceCount = useMemo(
    () => signals.filter((s) => s.confluence_tag === 'HIGH_CONFLUENCE').length,
    [signals]
  )

  useEffect(() => {
    let cancelled = false
    async function loadInitial() {
      try {
        setLoading(true)
        const [healthData, fundData, sigData] = await Promise.all([
          getHealth(),
          getFundamentals({ limit: 500 }),
          getSignals({ limit: 200 }),
        ])
        if (cancelled) return
        setActiveMode(healthData.mode)
        setRunning(healthData.running)
        setTrackedStocks(healthData.tracked_stocks)
        setUpstoxConfigured(healthData.upstox_configured)
        setFallbackReason(healthData.fallback_reason)
        setStatusMessage(healthData.status_message ?? null)
        setFundamentals(fundData)
        setSignals(sigData)
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to connect to backend API')
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    loadInitial()
    return () => {
      cancelled = true
    }
  }, [])

  const handleIncomingSignal = useCallback((sig: SignalRecord) => {
    setSignals((prev) => [sig, ...prev.slice(0, 299)])
    setFlashedIds((prev) => {
      const next = new Set(prev)
      next.add(sig.id)
      return next
    })
    window.setTimeout(() => {
      setFlashedIds((prev) => {
        const next = new Set(prev)
        next.delete(sig.id)
        return next
      })
    }, 2200)
  }, [])

  const handleHeartbeat = useCallback((mode: FeedMode, isRunning: boolean, stocksCount: number) => {
    setActiveMode(mode)
    setRunning(isRunning)
    setTrackedStocks(stocksCount)
  }, [])

  const { wsState } = useLiveSocket({
    onSignal: handleIncomingSignal,
    onModeHeartbeat: handleHeartbeat,
  })

  async function handleModeSwitch(mode: FeedMode, speed = replaySpeed, vol = volumeThreshold) {
    try {
      setSwitchingMode(true)
      const res = await switchFeedMode({
        mode,
        volume_threshold: vol,
        replay_speed: speed,
        stock_limit: 50,
      })
      setActiveMode(res.active_mode)
      setRunning(res.running)
      setUpstoxConfigured(res.upstox_configured)
      setFallbackReason(res.fallback_reason)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to switch mode')
    } finally {
      setSwitchingMode(false)
    }
  }

  async function handleSelectSymbol(symbol: string) {
    try {
      setDrawerError(null)
      setDrawerLoading(true)
      const detail = await getFundamentalDetail(symbol)
      setDrawerDetail(detail)
    } catch (err) {
      setDrawerError(err instanceof Error ? err.message : `Failed to load ${symbol}`)
    } finally {
      setDrawerLoading(false)
    }
  }

  const pageTitle =
    activeSection === 'FUNDAMENTALS'
      ? 'Fundamental Screener'
      : activeSection === 'HIGH_CONFLUENCE'
        ? 'High Confluence Signals'
        : 'Live Signals'

  return (
    <div className="flex min-h-screen bg-[#0a0a0c] text-zinc-100">
      <Sidebar
        activeSection={activeSection}
        signalsCount={signals.length}
        highConfluenceCount={highConfluenceCount}
        fundamentalsCount={fundamentals.length}
        wsState={wsState}
        activeMode={activeMode}
        running={running}
        trackedStocks={trackedStocks}
        onSelectSection={setActiveSection}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          wsState={wsState}
          activeMode={activeMode}
          upstoxConfigured={upstoxConfigured}
          fallbackReason={fallbackReason}
          statusMessage={statusMessage}
          replaySpeed={replaySpeed}
          searchQuery={searchQuery}
          switchingMode={switchingMode}
          onModeChange={handleModeSwitch}
          onReplaySpeedChange={setReplaySpeed}
          onSearchChange={setSearchQuery}
        />

        <div className="flex flex-1">
          <main className="min-w-0 flex-1 px-5 py-6">
            {error && (
              <div className="mb-4 rounded-lg border border-rose-500/25 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300">
                {error}
              </div>
            )}

            {/* Mobile Nav Tabs */}
            <div className="mb-4 flex lg:hidden items-center gap-1.5">
              {(
                [
                  ['SIGNALS', 'Live Signals'],
                  ['HIGH_CONFLUENCE', 'Confluence'],
                  ['FUNDAMENTALS', 'Screener'],
                ] as [NavSection, string][]
              ).map(([sec, label]) => (
                <button
                  key={sec}
                  type="button"
                  onClick={() => setActiveSection(sec)}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                    activeSection === sec
                      ? 'bg-white text-[#0a0a0c]'
                      : 'bg-[#121215] text-zinc-400'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="mb-5 flex items-baseline justify-between">
              <div>
                <h1 className="text-lg font-semibold tracking-tight text-white">{pageTitle}</h1>
                <p className="text-xs text-zinc-500">
                  {activeSection === 'FUNDAMENTALS'
                    ? '0–100 sector-aware fundamental scores across Nifty 500 constituents'
                    : 'Multi-timeframe SMA crossovers (5/20 & 50/200) · Click any row to expand'}
                </p>
              </div>
            </div>

            {activeSection === 'FUNDAMENTALS' ? (
              <FundamentalScreenerTab
                stocks={fundamentals}
                minScore={minScore}
                searchQuery={searchQuery}
                loading={loading}
                onSelectSymbol={handleSelectSymbol}
              />
            ) : (
              <LiveSignalsTab
                signals={signals}
                fundamentalsBySymbol={fundamentalsBySymbol}
                flashedIds={flashedIds}
                minScore={minScore}
                searchQuery={searchQuery}
                loading={loading}
                forceHighConfluence={activeSection === 'HIGH_CONFLUENCE'}
                onSelectSymbol={handleSelectSymbol}
              />
            )}
          </main>

          <RightRail
            signals={signals}
            fundamentals={fundamentals}
            volumeThreshold={volumeThreshold}
            minScore={minScore}
            onVolumeThresholdChange={setVolumeThreshold}
            onCommitVolumeThreshold={(val) => handleModeSwitch(activeMode, replaySpeed, val)}
            onMinScoreChange={setMinScore}
            onSelectSymbol={handleSelectSymbol}
          />
        </div>
      </div>

      <FundamentalDrawer
        detail={drawerDetail}
        loading={drawerLoading}
        error={drawerError}
        onClose={() => {
          setDrawerDetail(null)
          setDrawerError(null)
        }}
      />
    </div>
  )
}
