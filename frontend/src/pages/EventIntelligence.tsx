import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CalendarDays, Plus, X } from 'lucide-react'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, RiskBadge, StatusBadge } from '../components/Shared'

export const EventIntelligence: React.FC = () => {
  const qc = useQueryClient()
  const [category, setCategory] = useState('')
  const [viewMode, setViewMode] = useState<'list' | 'calendar' | 'timeline'>('list')
  const [showModal, setShowModal] = useState(false)
  const [form, setForm] = useState({
    name: '',
    category_name: 'Festivals',
    start_date: '2027-02-01',
    end_date: '2027-02-07',
    districts: 'Chennai, Madurai',
    official_reference: 'DEMO-NOTICE-CUSTOM-01',
    associated_fraud_categories: 'Fake Gift Offer, Unauthorized Fee',
    risk_score: 65,
    patrol_priority: 'High',
  })

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['events', category],
    queryFn: () => apiFetch(`/events${category ? `?category=${encodeURIComponent(category)}` : ''}`),
  })

  const createMut = useMutation({
    mutationFn: () =>
      apiFetch('/events', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          districts: form.districts.split(',').map((s) => s.trim()).filter(Boolean),
          associated_fraud_categories: form.associated_fraud_categories.split(',').map((s) => s.trim()).filter(Boolean),
        }),
      }),
    onSuccess: () => {
      setShowModal(false)
      qc.invalidateQueries({ queryKey: ['events'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const events = data?.events || []
  const categories = data?.categories || []

  // Simple January 2027 monthly grid
  const daysInJan = Array.from({ length: 31 }, (_, i) => i + 1)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">Event Intelligence Engine</h1>
          <p className="text-xs text-kk-muted">
            Supports any festival, welfare announcement, admission window, exam, disaster relief, or public deadline across Tamil Nadu.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="kk-input w-48">
            <option value="">All Categories</option>
            {categories.map((c: string) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
          <div className="flex overflow-hidden rounded border border-kk-border text-xs">
            {(['list', 'calendar', 'timeline'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setViewMode(m)}
                className={`px-2.5 py-1.5 capitalize ${viewMode === m ? 'bg-kk-accent text-white' : 'bg-kk-panelAlt text-kk-muted'}`}
              >
                {m}
              </button>
            ))}
          </div>
          <button onClick={() => setShowModal(true)} className="kk-btn-primary">
            <Plus size={13} /> Add Event
          </button>
        </div>
      </div>

      {viewMode === 'calendar' && (
        <div className="kk-card p-4">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold">
            <CalendarDays size={14} className="text-kk-accent" /> January 2027 Monitoring Calendar
          </div>
          <div className="grid grid-cols-7 gap-1.5 text-[10px]">
            {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d) => (
              <div key={d} className="py-1 text-center font-semibold uppercase text-kk-muted">{d}</div>
            ))}
            {daysInJan.map((day) => {
              const dateStr = `2027-01-${String(day).padStart(2, '0')}`
              const hits = events.filter((e: any) => e.start_date <= dateStr && e.end_date >= dateStr)
              return (
                <div key={day} className="min-h-[76px] rounded border border-kk-border bg-kk-panelAlt p-1.5">
                  <div className="font-mono text-[10px] text-kk-muted">{day}</div>
                  <div className="mt-1 space-y-0.5">
                    {hits.slice(0, 2).map((h: any) => (
                      <div
                        key={h.event_code}
                        className={`truncate rounded px-1 py-0.5 text-[9px] font-medium ${
                          h.risk_score >= 80 ? 'bg-red-500/20 text-red-300' : 'bg-kk-accent/20 text-blue-300'
                        }`}
                        title={h.name}
                      >
                        {h.name}
                      </div>
                    ))}
                    {hits.length > 2 && <div className="text-[9px] text-kk-muted">+{hits.length - 2} more</div>}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {viewMode === 'timeline' && (
        <div className="kk-card space-y-3 p-4">
          {events.map((e: any) => (
            <div key={e.event_code} className="flex flex-wrap items-center gap-4 border-l-2 border-kk-accent pl-4">
              <div className="w-36 shrink-0 font-mono text-[11px] text-kk-muted">
                {e.start_date} → {e.end_date}
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-kk-text">{e.name}</div>
                <div className="text-[11px] text-kk-muted">{e.risk_explanation}</div>
              </div>
              <RiskBadge level={e.patrol_priority} score={e.risk_score} />
            </div>
          ))}
        </div>
      )}

      {viewMode === 'list' && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {events.map((e: any) => (
            <div key={e.event_code} className="kk-card space-y-2.5 p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-mono text-[10px] text-kk-accent">{e.event_code}</div>
                  <h3 className="text-sm font-semibold text-kk-text">{e.name}</h3>
                  <div className="text-[11px] text-kk-muted">{e.category_name}</div>
                </div>
                <RiskBadge level={e.patrol_priority} score={e.risk_score} />
              </div>
              <div className="flex flex-wrap gap-3 font-mono text-[10px] text-kk-muted">
                <span>Window: {e.start_date} to {e.end_date}</span>
                <span>Ref: {e.official_reference || 'Pending'}</span>
              </div>
              <div className="text-[11px] text-kk-muted">{e.risk_explanation}</div>
              <div className="flex flex-wrap gap-1">
                {(e.associated_fraud_categories || []).map((f: string) => (
                  <span key={f} className="rounded border border-kk-border bg-kk-panelAlt px-2 py-0.5 text-[10px] text-kk-text">
                    {f}
                  </span>
                ))}
              </div>
              <div className="flex items-center justify-between border-t border-kk-border pt-2 text-[11px]">
                <span className="text-kk-muted">
                  Districts: {(e.districts || []).slice(0, 4).join(', ')}
                </span>
                <span className="font-mono">
                  <StatusBadge status={`${e.threat_count}/${e.content_count} flagged`} />
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="kk-card w-full max-w-lg space-y-3 p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Create Public Event Monitoring Window</h2>
              <button onClick={() => setShowModal(false)} className="text-kk-muted hover:text-kk-text"><X size={16} /></button>
            </div>
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Event Name" className="kk-input" />
            <div className="grid grid-cols-2 gap-2">
              <select value={form.category_name} onChange={(e) => setForm({ ...form, category_name: e.target.value })} className="kk-input">
                {categories.map((c: string) => <option key={c} value={c}>{c}</option>)}
              </select>
              <select value={form.patrol_priority} onChange={(e) => setForm({ ...form, patrol_priority: e.target.value })} className="kk-input">
                {['Low', 'Medium', 'High', 'Critical'].map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} className="kk-input" />
              <input type="date" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} className="kk-input" />
            </div>
            <input value={form.districts} onChange={(e) => setForm({ ...form, districts: e.target.value })} placeholder="Districts (comma-separated)" className="kk-input" />
            <input value={form.official_reference} onChange={(e) => setForm({ ...form, official_reference: e.target.value })} placeholder="Official Notice Reference" className="kk-input" />
            <input value={form.associated_fraud_categories} onChange={(e) => setForm({ ...form, associated_fraud_categories: e.target.value })} placeholder="Associated Fraud Categories" className="kk-input" />
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setShowModal(false)} className="kk-btn-secondary">Cancel</button>
              <button onClick={() => createMut.mutate()} disabled={!form.name.trim() || createMut.isPending} className="kk-btn-primary">
                Save Event
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
