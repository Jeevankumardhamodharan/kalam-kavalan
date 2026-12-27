import React, { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  Bot,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  FileSearch,
  FileText,
  Globe,
  LayoutDashboard,
  LogOut,
  MapPin,
  Megaphone,
  MessageSquare,
  Moon,
  Network,
  Play,
  RotateCcw,
  ScrollText,
  Search,
  Settings,
  ShieldAlert,
  Sun,
  TrendingUp,
} from 'lucide-react'
import { apiFetch, WS_URL } from '../api'
import { useAppStore } from '../store'
import { BrandLogo } from './Shared'

const NAV_ITEMS = [
  { to: '/', label: 'Command Centre', icon: LayoutDashboard },
  { to: '/patrol', label: 'Live Cyber Patrol', icon: Activity },
  { to: '/events', label: 'Event Intelligence', icon: CalendarDays },
  { to: '/forecasting', label: 'Threat Forecasting', icon: TrendingUp },
  { to: '/threats', label: 'Threat Intelligence', icon: ShieldAlert },
  { to: '/campaigns', label: 'Campaign Intelligence', icon: Network },
  { to: '/geospatial', label: 'Geospatial Intelligence', icon: MapPin },
  { to: '/agents', label: 'AI Agent Centre', icon: Bot },
  { to: '/evidence', label: 'Evidence Management', icon: FileSearch },
  { to: '/review', label: 'Officer Review', icon: ClipboardCheck },
  { to: '/reports', label: 'Intelligence Reports', icon: FileText },
  { to: '/awareness', label: 'Public Awareness', icon: Megaphone },
  { to: '/copilot', label: 'AI Intelligence Copilot', icon: MessageSquare },
  { to: '/settings', label: 'System Settings', icon: Settings },
  { to: '/audit', label: 'Audit Logs', icon: ScrollText },
]

export const Layout: React.FC = () => {
  const {
    user,
    clearAuth,
    theme,
    toggleTheme,
    sidebarCollapsed,
    toggleSidebar,
    globalSearch,
    setGlobalSearch,
    patrolStatus,
    setPatrolStatus,
    wsConnected,
    setWsConnected,
    notifications,
    addNotification,
    clearNotifications,
    setLastDemoResult,
  } = useAppStore()
  const location = useLocation()
  const navigate = useNavigate()
  const [notifOpen, setNotifOpen] = useState(false)
  const [demoRunning, setDemoRunning] = useState(false)

  // Live WebSocket stream
  useEffect(() => {
    let ws: WebSocket | null = null
    let closed = false
    let retryTimer: any

    const connect = () => {
      if (closed) return
      try {
        ws = new WebSocket(WS_URL)
        ws.onopen = () => setWsConnected(true)
        ws.onclose = () => {
          setWsConnected(false)
          if (!closed) retryTimer = setTimeout(connect, 4000)
        }
        ws.onerror = () => setWsConnected(false)
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data)
            if (msg.type === 'patrol_state' && msg.data?.status) {
              setPatrolStatus(msg.data.status)
              addNotification({
                title: 'Patrol State Updated',
                detail: `Monitoring state changed to ${msg.data.status}.`,
                severity: 'info',
              })
            } else if (msg.type === 'demo_agent_step') {
              addNotification({
                title: `${msg.data.agent_id} Completed`,
                detail: msg.data.task,
                severity: 'info',
              })
            } else if (msg.type === 'demo_completed') {
              addNotification({
                title: 'Flagship Demonstration Completed',
                detail: `Alert ${msg.data.alert_code} and Report ${msg.data.report_code} generated.`,
                severity: 'critical',
              })
            } else if (msg.type === 'officer_decision') {
              addNotification({
                title: 'Officer Decision Recorded',
                detail: `${msg.data.alert_code}: ${msg.data.decision}`,
                severity: 'success',
              })
            } else if (msg.type === 'content_analyzed') {
              addNotification({
                title: 'New Content Analysed',
                detail: `${msg.data.content_id} scored ${msg.data.risk_score} (${msg.data.risk_level}).`,
                severity: msg.data.risk_score >= 50 ? 'warning' : 'info',
              })
            }
          } catch {
            // ignore malformed
          }
        }
      } catch {
        setWsConnected(false)
      }
    }
    connect()
    return () => {
      closed = true
      clearTimeout(retryTimer)
      ws?.close()
    }
  }, [addNotification, setPatrolStatus, setWsConnected])

  const currentNav = NAV_ITEMS.find((n) => n.to === location.pathname) || NAV_ITEMS[0]
  const canRunDemo = user && ['Administrator', 'Supervisor', 'Analyst'].includes(user.role)

  const handleRunDemo = async () => {
    setDemoRunning(true)
    try {
      const res = await apiFetch('/demo/run', { method: 'POST' })
      setLastDemoResult(res)
      addNotification({
        title: `Demonstration Run ${res.run_id}`,
        detail: `Flagged ${res.alert_code}. Review & approval required.`,
        severity: 'warning',
      })
      navigate('/agents')
    } catch (e: any) {
      addNotification({ title: 'Demonstration Failed', detail: e.message, severity: 'critical' })
    } finally {
      setDemoRunning(false)
    }
  }

  const handleResetDemo = async () => {
    try {
      await apiFetch('/demo/reset', { method: 'POST' })
      setLastDemoResult(null)
      addNotification({ title: 'Demonstration Reset', detail: 'Ready to replay flagship scenario.', severity: 'info' })
    } catch (e: any) {
      addNotification({ title: 'Reset Failed', detail: e.message, severity: 'critical' })
    }
  }

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (globalSearch.trim()) {
      navigate(`/threats?q=${encodeURIComponent(globalSearch.trim())}`)
    }
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-kk-bg text-kk-text">
      {/* Collapsible Left Navigation Sidebar */}
      <aside
        className={`flex shrink-0 flex-col border-r border-kk-border bg-kk-sidebar transition-all duration-200 ${
          sidebarCollapsed ? 'w-16' : 'w-60'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-kk-border px-3">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <BrandLogo size={28} />
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <div className="truncate text-xs font-bold tracking-wider text-kk-text">
                  KALAM KAVALAN
                </div>
                <div className="truncate font-mono text-[9px] uppercase tracking-widest text-kk-teal">
                  Cyber Intelligence
                </div>
              </div>
            )}
          </div>
          <button
            onClick={toggleSidebar}
            className="rounded p-1 text-kk-muted hover:bg-kk-panel hover:text-kk-text"
            aria-label="Toggle sidebar"
          >
            {sidebarCollapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
          </button>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2 py-2.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                title={item.label}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[12px] font-medium transition ${
                    isActive
                      ? 'bg-kk-accent/15 text-kk-accent'
                      : 'text-kk-muted hover:bg-kk-panel hover:text-kk-text'
                  }`
                }
              >
                <Icon size={16} className="shrink-0" />
                {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            )
          })}
        </nav>

        <div className="border-t border-kk-border p-2.5">
          {!sidebarCollapsed && (
            <div className="mb-2 rounded border border-kk-border bg-kk-panelAlt px-2.5 py-2">
              <div className="truncate text-[11px] font-semibold text-kk-text">{user?.full_name}</div>
              <div className="flex items-center justify-between font-mono text-[10px] text-kk-muted">
                <span>{user?.role}</span>
                <span>{user?.badge_code}</span>
              </div>
            </div>
          )}
          <button
            onClick={() => {
              clearAuth()
              navigate('/login')
            }}
            className="flex w-full items-center justify-center gap-2 rounded-md border border-kk-border px-2.5 py-1.5 text-[11px] font-medium text-kk-muted hover:border-red-500/40 hover:text-red-400"
          >
            <LogOut size={14} />
            {!sidebarCollapsed && <span>Sign Out</span>}
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Fixed Top Header Bar */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-kk-border bg-kk-sidebar px-4">
          <div className="flex min-w-0 items-center gap-3">
            <div className="hidden items-center gap-1.5 text-[11px] text-kk-muted sm:flex">
              <Globe size={13} className="text-kk-accent" />
              <span>SOC</span>
              <span>/</span>
              <span className="font-semibold text-kk-text">{currentNav.label}</span>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded border border-kk-border bg-kk-panelAlt px-2 py-0.5 font-mono text-[10px]">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  patrolStatus === 'Running' ? 'bg-emerald-400' : patrolStatus === 'Paused' ? 'bg-amber-400' : 'bg-red-400'
                }`}
              />
              Patrol: {patrolStatus}
            </span>
            <span className="hidden items-center gap-1 rounded border border-kk-border bg-kk-panelAlt px-2 py-0.5 font-mono text-[10px] text-kk-muted lg:inline-flex">
              <span className={`h-1.5 w-1.5 rounded-full ${wsConnected ? 'bg-kk-teal' : 'bg-slate-500'}`} />
              {wsConnected ? 'Live Stream' : 'Reconnecting'}
            </span>
          </div>

          <form onSubmit={handleSearchSubmit} className="relative hidden w-64 md:block">
            <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-kk-muted" />
            <input
              value={globalSearch}
              onChange={(e) => setGlobalSearch(e.target.value)}
              placeholder="Search IDs, events, districts..."
              className="w-full rounded-md border border-kk-border bg-kk-panelAlt py-1.5 pl-8 pr-2 text-xs text-kk-text placeholder:text-kk-muted focus:border-kk-accent focus:outline-none"
            />
          </form>

          <div className="flex items-center gap-2">
            {canRunDemo && (
              <>
                <button
                  onClick={handleRunDemo}
                  disabled={demoRunning}
                  className="kk-btn-primary whitespace-nowrap py-1.5 text-[11px]"
                >
                  <Play size={12} />
                  {demoRunning ? 'Running...' : 'Run Demonstration'}
                </button>
                <button
                  onClick={handleResetDemo}
                  title="Reset Flagship Demonstration"
                  className="kk-btn-secondary p-1.5"
                >
                  <RotateCcw size={13} />
                </button>
              </>
            )}

            <button
              onClick={toggleTheme}
              title="Toggle light/dark mode"
              className="kk-btn-secondary p-1.5"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun size={14} /> : <Moon size={14} />}
            </button>

            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                className="kk-btn-secondary relative p-1.5"
                aria-label="Notifications"
              >
                <Bell size={14} />
                {notifications.length > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-500 px-1 font-mono text-[9px] font-bold text-white">
                    {notifications.length}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 top-10 z-50 w-80 rounded-lg border border-kk-border bg-kk-panel shadow-xl">
                  <div className="flex items-center justify-between border-b border-kk-border px-3 py-2">
                    <span className="text-xs font-semibold">Live Notification Centre</span>
                    <button onClick={clearNotifications} className="text-[10px] text-kk-accent hover:underline">
                      Clear
                    </button>
                  </div>
                  <div className="max-h-72 divide-y divide-kk-border overflow-y-auto">
                    {notifications.length === 0 ? (
                      <div className="p-4 text-center text-xs text-kk-muted">No recent events.</div>
                    ) : (
                      notifications.map((n) => (
                        <div key={n.id} className="px-3 py-2 text-xs">
                          <div className="font-medium text-kk-text">{n.title}</div>
                          <div className="mt-0.5 text-[11px] text-kk-muted">{n.detail}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Scrollable Module Body */}
        <main className="flex-1 overflow-y-auto p-4 md:p-5">
          <div className="mb-3 flex items-center justify-between rounded border border-amber-500/25 bg-amber-500/10 px-3 py-1.5 text-[11px] text-amber-200">
            <span>
              SYNTHETIC DEMONSTRATION ENVIRONMENT: Dashboard metrics reflect stored synthetic demonstration records. Prototype risk thresholds require field validation.
            </span>
          </div>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
