import { BarChart3, Radio, Sparkles, Zap } from 'lucide-react'
import type { WsConnectionState } from '../hooks/useLiveSocket'
import type { FeedMode } from '../types'

export type NavSection = 'SIGNALS' | 'HIGH_CONFLUENCE' | 'FUNDAMENTALS'

interface SidebarProps {
  activeSection: NavSection
  signalsCount: number
  highConfluenceCount: number
  fundamentalsCount: number
  wsState: WsConnectionState
  activeMode: FeedMode
  running: boolean
  trackedStocks: number
  onSelectSection: (section: NavSection) => void
}

export function Sidebar({
  activeSection,
  signalsCount,
  highConfluenceCount,
  fundamentalsCount,
  wsState,
  activeMode,
  running,
  trackedStocks,
  onSelectSection,
}: SidebarProps) {
  const navItems: {
    id: NavSection
    label: string
    icon: typeof Zap
    badge?: number
  }[] = [
    { id: 'SIGNALS', label: 'Live Signals', icon: Zap, badge: signalsCount },
    {
      id: 'HIGH_CONFLUENCE',
      label: 'High Confluence',
      icon: Sparkles,
      badge: highConfluenceCount,
    },
    { id: 'FUNDAMENTALS', label: 'Screener', icon: BarChart3, badge: fundamentalsCount },
  ]

  return (
    <aside className="hidden lg:flex lg:w-[224px] lg:shrink-0 lg:flex-col lg:justify-between border-r border-white/[0.06] bg-[#0a0a0c] px-3 py-5">
      <div>
        {/* Brand Mark */}
        <div className="mb-7 flex items-center gap-2.5 px-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-white text-[#0a0a0c] font-bold text-xs tracking-tighter">
            N5
          </div>
          <span className="text-[15px] font-semibold tracking-tight text-white">
            NIFTY<span className="text-zinc-500 font-normal">.500</span>
          </span>
        </div>

        {/* Navigation */}
        <nav className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon
            const active = activeSection === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSection(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-[13px] font-medium transition cursor-pointer ${
                  active
                    ? 'bg-[#18181c] text-white'
                    : 'text-zinc-400 hover:bg-[#121215] hover:text-zinc-200'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={`h-4 w-4 ${active ? 'text-white' : 'text-zinc-500'}`}
                  />
                  {item.label}
                </span>
                {item.badge !== undefined && (
                  <span
                    className={`rounded-md px-1.5 py-0.5 font-mono text-[11px] tabular-nums ${
                      active ? 'bg-white/10 text-zinc-200' : 'text-zinc-500'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            )
          })}
        </nav>
      </div>

      {/* Bottom Engine Status Card (matching reference sidebar footer) */}
      <div className="space-y-3">
        <div className="rounded-xl border border-white/[0.06] bg-[#121215] p-3.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
              Feed Engine
            </span>
            <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-zinc-300">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  wsState === 'Connected' ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              {wsState}
            </span>
          </div>

          <div className="mt-2.5 flex items-center gap-2">
            <Radio className="h-3.5 w-3.5 text-zinc-400" />
            <span className="font-mono text-xs font-semibold text-white">{activeMode}</span>
            <span className="text-[11px] text-zinc-500">· {running ? 'Active' : 'Idle'}</span>
          </div>
          <p className="mt-1 text-[11px] text-zinc-500 tabular-nums">
            {trackedStocks} constituents monitored
          </p>
        </div>

        <div className="flex items-center gap-2.5 px-2 py-1">
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-[#18181c] border border-white/[0.08] text-[11px] font-semibold text-zinc-300">
            IN
          </div>
          <div className="min-w-0">
            <div className="truncate text-xs font-medium text-zinc-200">NSE Terminal</div>
            <div className="truncate text-[11px] text-zinc-500">Part 4 · Chart-Free</div>
          </div>
        </div>
      </div>
    </aside>
  )
}
