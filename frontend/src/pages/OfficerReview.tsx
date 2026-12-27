import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2 } from 'lucide-react'
import { apiFetch } from '../api'
import { useAppStore } from '../store'
import { ErrorPanel, LoadingSkeleton, RiskBadge, StatusBadge } from '../components/Shared'

const DECISIONS = [
  'Confirmed misleading claim',
  'False positive',
  'Insufficient evidence',
  'Further investigation required',
]

export const OfficerReview: React.FC = () => {
  const qc = useQueryClient()
  const addNotification = useAppStore((s) => s.addNotification)
  const [statusFilter, setStatusFilter] = useState('')
  const [selectedCode, setSelectedCode] = useState<string>('')
  const [comments, setComments] = useState('')
  const [escalatedTo, setEscalatedTo] = useState('')

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['alerts', statusFilter],
    queryFn: () => apiFetch(`/alerts${statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : ''}`),
  })

  const alerts = data?.alerts || []
  const active = alerts.find((a: any) => a.alert_code === selectedCode) || alerts[0]

  const reviewMut = useMutation({
    mutationFn: (decision: string) =>
      apiFetch(`/alerts/${active.alert_code}/review`, {
        method: 'POST',
        body: JSON.stringify({ decision, comments, escalated_to: escalatedTo }),
      }),
    onSuccess: (res) => {
      setComments('')
      qc.invalidateQueries({ queryKey: ['alerts'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      qc.invalidateQueries({ queryKey: ['audit'] })
      addNotification({
        title: `Decision Recorded: ${res.alert_code}`,
        detail: `${res.decision} (Status → ${res.status})`,
        severity: 'success',
      })
    },
    onError: (e: any) => addNotification({ title: 'Decision Denied', detail: e.message, severity: 'warning' }),
  })

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold">Officer Review Queue & Human Oversight</h1>
          <p className="text-xs text-kk-muted">
            Lifecycle: New Alert → Evidence Collection → AI Verification → Officer Review → Decision → Resolution → Feedback.
          </p>
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="kk-input w-48">
          <option value="">All Alert Statuses</option>
          <option value="New Alert">New Alert</option>
          <option value="Officer Review">Officer Review</option>
          <option value="AI Verification">AI Verification</option>
          <option value="Resolved">Resolved</option>
          <option value="Dismissed">Dismissed</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Priority Queue */}
        <div className="kk-card max-h-[640px] space-y-2 overflow-y-auto p-3">
          {alerts.map((a: any) => (
            <button
              key={a.alert_code}
              onClick={() => setSelectedCode(a.alert_code)}
              className={`w-full rounded border p-2.5 text-left transition ${
                active?.alert_code === a.alert_code ? 'border-kk-accent bg-kk-accent/10' : 'border-kk-border bg-kk-panelAlt'
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="font-mono text-[10px] text-kk-accent">
                  {a.alert_code}
                  {a.is_flagship && <span className="ml-1 rounded bg-red-500/20 px-1 text-[9px] text-red-300">FLAGSHIP</span>}
                </span>
                <RiskBadge level={a.risk_level} score={a.risk_score} />
              </div>
              <div className="mt-1 text-xs font-semibold text-kk-text">{a.title}</div>
              <div className="mt-1 flex items-center justify-between">
                <span className="text-[10px] text-kk-muted">{a.district}</span>
                <StatusBadge status={a.decision || a.status} />
              </div>
            </button>
          ))}
        </div>

        {/* Side-by-side comparison & Decision Panel */}
        <div className="kk-card space-y-4 p-4 lg:col-span-2">
          {active ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-kk-border pb-3">
                <div>
                  <div className="font-mono text-xs text-kk-accent">{active.alert_code} • Campaign: {active.campaign_code || 'Single'}</div>
                  <h2 className="text-base font-semibold">{active.title}</h2>
                  <div className="mt-0.5 text-[11px] text-kk-muted">
                    Assigned: {active.assigned_officer} • Confidence: {(active.confidence * 100).toFixed(0)}%
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <RiskBadge level={active.risk_level} score={active.risk_score} />
                  <StatusBadge status={active.status} />
                </div>
              </div>

              {/* Side-by-Side Comparison */}
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded border border-red-500/30 bg-red-500/5 p-3">
                  <div className="mb-1 flex items-center justify-between text-[10px] font-semibold uppercase text-red-300">
                    <span>Flagged Content / Evidence</span>
                    <span className="font-mono">{active.evidence_code || 'N/A'}</span>
                  </div>
                  <p className="text-xs leading-relaxed text-kk-text">{active.evidence_text || active.summary}</p>
                </div>
                <div className="rounded border border-emerald-500/30 bg-emerald-500/5 p-3">
                  <div className="mb-1 flex items-center justify-between text-[10px] font-semibold uppercase text-emerald-300">
                    <span>Official Notice In Force</span>
                    <span className="font-mono">{active.official_notice?.reference_code || 'None'}</span>
                  </div>
                  {active.official_notice ? (
                    <>
                      <p className="text-xs leading-relaxed text-kk-text">{active.official_notice.notice_text}</p>
                      <div className="mt-2 font-mono text-[10px] text-emerald-300">
                        Official Fee: ₹{active.official_notice.official_fee}
                      </div>
                    </>
                  ) : (
                    <p className="text-xs text-amber-300">No official notice found on record date. Verification pending.</p>
                  )}
                </div>
              </div>

              {/* Highlighted Discrepancies */}
              {(active.discrepancy_summary || []).length > 0 && (
                <div className="space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase text-kk-muted">Highlighted Discrepancies</div>
                  {active.discrepancy_summary.map((d: any, i: number) => (
                    <div key={i} className="flex items-start gap-2 rounded border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs">
                      <AlertTriangle size={14} className="mt-0.5 shrink-0 text-amber-400" />
                      <div>
                        <div className="font-semibold text-amber-200">
                          {d.field}: Claimed <span className="font-mono">{d.claimed}</span> vs Official <span className="font-mono">{d.official}</span>
                        </div>
                        <div className="text-[11px] text-kk-muted">{d.explanation}</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Decision Controls */}
              <div className="space-y-2.5 rounded border border-kk-border bg-kk-panelAlt p-3">
                <div className="text-xs font-semibold">Record Authorized Officer Decision</div>
                <textarea
                  value={comments}
                  onChange={(e) => setComments(e.target.value)}
                  rows={2}
                  placeholder="Enter review notes, verification remarks, or dismissal rationale..."
                  className="kk-input"
                />
                <input
                  value={escalatedTo}
                  onChange={(e) => setEscalatedTo(e.target.value)}
                  placeholder="Assign / Escalate officer name (optional)"
                  className="kk-input"
                />
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {DECISIONS.map((dec) => (
                    <button
                      key={dec}
                      disabled={reviewMut.isPending}
                      onClick={() => reviewMut.mutate(dec)}
                      className={`rounded border px-3 py-2 text-xs font-semibold transition ${
                        dec === 'Confirmed misleading claim'
                          ? 'border-red-500/40 bg-red-500/15 text-red-300 hover:bg-red-500/25'
                          : dec === 'False positive'
                          ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25'
                          : 'border-kk-border bg-kk-panel text-kk-text hover:border-kk-accent'
                      }`}
                    >
                      {dec}
                    </button>
                  ))}
                </div>
                <p className="text-[10px] text-kk-muted">
                  All public warnings and external actions require explicit human approval in Public Awareness.
                </p>
              </div>

              {/* Review History */}
              {(active.reviews || []).length > 0 && (
                <div className="space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase text-kk-muted">Decision History</div>
                  {active.reviews.map((r: any, idx: number) => (
                    <div key={idx} className="flex items-start justify-between rounded border border-kk-border bg-kk-panelAlt p-2.5 text-xs">
                      <div>
                        <div className="flex items-center gap-1.5 font-semibold">
                          <CheckCircle2 size={13} className="text-emerald-400" />
                          <span>{r.decision}</span>
                          <span className="font-normal text-kk-muted">by {r.reviewer_name}</span>
                        </div>
                        {r.comments && <div className="mt-0.5 text-[11px] text-kk-muted">{r.comments}</div>}
                      </div>
                      <span className="font-mono text-[10px] text-kk-muted">{r.created_at?.slice(0, 16).replace('T', ' ')}</span>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <div className="text-xs text-kk-muted">No alerts match the selected filter.</div>
          )}
        </div>
      </div>
    </div>
  )
}
