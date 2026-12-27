import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  Bot,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Database,
  FileText,
  Network,
  ShieldAlert,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, RiskBadge, StatusBadge } from '../components/Shared'

const PIE_COLORS = ['#2684FF', '#14B8A6', '#F59E0B', '#EF4444', '#8B5CF6', '#EC4899']

export const CommandCentre: React.FC = () => {
  const navigate = useNavigate()
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => apiFetch('/dashboard'),
    refetchInterval: 20000,
  })

  if (isLoading) return <LoadingSkeleton rows={8} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const k = data.kpis
  const metricCards = [
    { label: 'Total Content Analysed', value: k.total_content_analysed, icon: FileText, to: '/threats', accent: 'text-kk-accent' },
    { label: 'Active Patrol Tasks', value: k.active_patrol_tasks, icon: Activity, to: '/patrol', accent: 'text-kk-teal' },
    { label: 'Potential Threats', value: k.potential_threats_detected, icon: AlertTriangle, to: '/threats?risk=High', accent: 'text-amber-400' },
    { label: 'High-Priority Alerts', value: k.high_priority_alerts, icon: ShieldAlert, to: '/review', accent: 'text-red-400' },
    { label: 'Pending Officer Reviews', value: k.pending_officer_reviews, icon: ClipboardCheck, to: '/review', accent: 'text-orange-400' },
    { label: 'Verified Incidents', value: k.verified_incidents, icon: CheckCircle2, to: '/review', accent: 'text-emerald-400' },
    { label: 'Active Campaigns', value: k.active_campaigns, icon: Network, to: '/campaigns', accent: 'text-blue-400' },
    { label: 'Upcoming Public Events', value: k.upcoming_events, icon: CalendarDays, to: '/events', accent: 'text-kk-teal' },
  ]

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-kk-text">Command Centre</h1>
          <p className="text-xs text-kk-muted">
            Operational overview calculated live from stored records. Click any KPI card to drill into filtered records.
          </p>
        </div>
        <div className="flex items-center gap-2 font-mono text-[11px] text-kk-muted">
          <Clock size={13} className="text-kk-accent" />
          <span>Avg Alert Response: {data.response_stats.avg_minutes} min</span>
          <span className="text-kk-border">|</span>
          <span>Resolved: {data.response_stats.resolved_count}</span>
        </div>
      </div>

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {metricCards.map((m) => {
          const Icon = m.icon
          return (
            <button
              key={m.label}
              onClick={() => navigate(m.to)}
              className="kk-card flex items-center justify-between p-3.5 text-left transition hover:border-kk-accent"
            >
              <div>
                <div className="text-[11px] font-medium text-kk-muted">{m.label}</div>
                <div className="mt-1 font-mono text-2xl font-bold text-kk-text">{m.value}</div>
              </div>
              <Icon size={20} className={m.accent} />
            </button>
          )
        })}
      </div>

      {/* Main Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="kk-card p-4 lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-kk-text">
              Threat Detection Timeline
            </h2>
            <span className="font-mono text-[10px] text-kk-muted">Daily ingested vs flagged (score ≥50)</span>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.timeline}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#111E32', border: '1px solid #1E324F', fontSize: 11 }} />
                <Area type="monotone" dataKey="total" name="Total Analysed" stroke="#2684FF" fill="#2684FF" fillOpacity={0.18} />
                <Area type="monotone" dataKey="high_risk" name="High/Critical Risk" stroke="#EF4444" fill="#EF4444" fillOpacity={0.22} />
                <Area type="monotone" dataKey="verified" name="Verified Consistent" stroke="#22C55E" fill="#22C55E" fillOpacity={0.12} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="kk-card p-4">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide text-kk-text">
            Threat Category Distribution
          </h2>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.categories}
                  dataKey="count"
                  nameKey="category"
                  cx="50%"
                  cy="50%"
                  innerRadius={45}
                  outerRadius={78}
                  paddingAngle={2}
                >
                  {data.categories.map((_: any, i: number) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ background: '#111E32', border: '1px solid #1E324F', fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-1 flex flex-wrap gap-2">
            {data.categories.slice(0, 5).map((c: any, i: number) => (
              <span key={c.category} className="inline-flex items-center gap-1 text-[10px] text-kk-muted">
                <span className="h-2 w-2 rounded-full" style={{ background: PIE_COLORS[i % PIE_COLORS.length] }} />
                {c.category} ({c.count})
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* District Risk + Upcoming Events + Agent Health */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="kk-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-kk-text">
              District Aggregated Risk
            </h2>
            <button onClick={() => navigate('/geospatial')} className="text-[11px] text-kk-accent hover:underline">
              Open Map
            </button>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.district_risk.slice(0, 8)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis type="category" dataKey="district" width={88} tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#111E32', border: '1px solid #1E324F', fontSize: 11 }} />
                <Bar dataKey="threats" name="Flagged Threats" fill="#EF4444" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="kk-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-kk-text">
              Upcoming Event Risk Overview
            </h2>
            <button onClick={() => navigate('/events')} className="text-[11px] text-kk-accent hover:underline">
              Calendar
            </button>
          </div>
          <div className="space-y-2">
            {data.upcoming_events.map((e: any) => (
              <button
                key={e.event_code}
                onClick={() => navigate('/events')}
                className="flex w-full items-center justify-between rounded border border-kk-border bg-kk-panelAlt px-3 py-2 text-left hover:border-kk-accent"
              >
                <div className="min-w-0 pr-2">
                  <div className="truncate text-xs font-medium text-kk-text">{e.name}</div>
                  <div className="font-mono text-[10px] text-kk-muted">
                    {e.start_date} • {e.category_name}
                  </div>
                </div>
                <RiskBadge level={e.patrol_priority} score={e.risk_score} />
              </button>
            ))}
          </div>
        </div>

        <div className="kk-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-kk-text">
              <Bot size={14} className="text-kk-teal" /> AI Agent Health Monitor
            </h2>
            <button onClick={() => navigate('/agents')} className="text-[11px] text-kk-accent hover:underline">
              Centre
            </button>
          </div>
          <div className="grid grid-cols-1 gap-1.5">
            {data.agent_health.map((a: any) => (
              <div key={a.agent_id} className="flex items-center justify-between rounded border border-kk-border bg-kk-panelAlt px-2.5 py-1.5 text-[11px]">
                <div className="flex min-w-0 items-center gap-2">
                  <span className="font-mono text-[10px] text-kk-accent">{a.agent_id}</span>
                  <span className="truncate text-kk-text">{a.name}</span>
                </div>
                <span className="font-mono text-[10px] text-emerald-400">{a.last_duration_ms.toFixed(0)}ms</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Live Feed + Officer Decisions + Data Sources */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="kk-card overflow-hidden lg:col-span-2">
          <div className="flex items-center justify-between border-b border-kk-border px-4 py-3">
            <h2 className="text-xs font-semibold uppercase tracking-wide">Live Intelligence Feed</h2>
            <button onClick={() => navigate('/patrol')} className="text-[11px] text-kk-accent hover:underline">
              Open Patrol
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-kk-border bg-kk-panelAlt text-[10px] uppercase text-kk-muted">
                <tr>
                  <th className="px-3 py-2">Content ID</th>
                  <th className="px-3 py-2">Language</th>
                  <th className="px-3 py-2">Event</th>
                  <th className="px-3 py-2">District</th>
                  <th className="px-3 py-2">Risk</th>
                  <th className="px-3 py-2">Verification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-kk-border">
                {data.live_feed.map((r: any) => (
                  <tr
                    key={r.content_id}
                    onClick={() => navigate(`/threats?q=${encodeURIComponent(r.content_id)}`)}
                    className="cursor-pointer hover:bg-kk-panelAlt"
                  >
                    <td className="px-3 py-2 font-mono text-[11px] text-kk-accent">{r.content_id}</td>
                    <td className="px-3 py-2">{r.language_label}</td>
                    <td className="max-w-[180px] truncate px-3 py-2">{r.event_name}</td>
                    <td className="px-3 py-2 text-kk-muted">{r.district}</td>
                    <td className="px-3 py-2">
                      <RiskBadge level={r.risk_level} score={r.risk_score} />
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge status={r.verification_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="space-y-4">
          <div className="kk-card p-4">
            <h2 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide">
              <Database size={14} className="text-kk-accent" /> Data Source Availability
            </h2>
            <div className="space-y-2">
              {data.data_sources.map((s: any) => (
                <div key={s.source_code} className="flex items-center justify-between text-[11px]">
                  <span className="truncate pr-2 text-kk-text">{s.name}</span>
                  <StatusBadge status={s.availability_status} />
                </div>
              ))}
            </div>
          </div>

          <div className="kk-card p-4">
            <h2 className="mb-2.5 text-xs font-semibold uppercase tracking-wide">Recent Officer Decisions</h2>
            <div className="space-y-2">
              {data.recent_decisions.length === 0 ? (
                <div className="text-xs text-kk-muted">No recorded decisions yet.</div>
              ) : (
                data.recent_decisions.map((d: any, i: number) => (
                  <div key={i} className="rounded border border-kk-border bg-kk-panelAlt p-2 text-[11px]">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-kk-accent">{d.alert_code}</span>
                      <StatusBadge status={d.decision} />
                    </div>
                    <div className="mt-1 text-kk-muted">{d.reviewer_name}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
