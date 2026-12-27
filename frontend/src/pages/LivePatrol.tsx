import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, Pause, Play, Plus, RefreshCw, Square, Upload } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { API_BASE, apiFetch } from '../api'
import { useAppStore } from '../store'
import { ErrorPanel, LoadingSkeleton, RiskBadge, StatusBadge } from '../components/Shared'

export const LivePatrol: React.FC = () => {
  const qc = useQueryClient()
  const { setPatrolStatus, addNotification, token } = useAppStore()
  const [msgText, setMsgText] = useState('')
  const [msgEvent, setMsgEvent] = useState('EVT-TN-PONGAL-2027')
  const [msgDistrict, setMsgDistrict] = useState('Chennai')
  const [submitRes, setSubmitRes] = useState<any>(null)
  const [uploadRes, setUploadRes] = useState<any>(null)
  const [evalBudget, setEvalBudget] = useState(120)
  const [evalData, setEvalData] = useState<any>(null)
  const [evalLoading, setEvalLoading] = useState(false)

  const { data: patrol, isLoading, error, refetch } = useQuery({
    queryKey: ['patrol'],
    queryFn: () => apiFetch('/patrol/status'),
  })

  const { data: feed } = useQuery({
    queryKey: ['patrol-feed'],
    queryFn: () => apiFetch('/content?page_size=20'),
  })

  const controlMut = useMutation({
    mutationFn: (action: string) =>
      apiFetch('/patrol/control', { method: 'POST', body: JSON.stringify({ action }) }),
    onSuccess: (res) => {
      setPatrolStatus(res.patrol_state.status)
      qc.invalidateQueries({ queryKey: ['patrol'] })
    },
    onError: (e: any) => addNotification({ title: 'Patrol Action Denied', detail: e.message, severity: 'warning' }),
  })

  const rebalanceMut = useMutation({
    mutationFn: () => apiFetch(`/patrol/rebalance?total_budget=${evalBudget}`, { method: 'POST' }),
    onSuccess: () => {
      addNotification({ title: 'Patrol Rebalanced', detail: 'Adaptive plan updated within fixed budget.', severity: 'success' })
      qc.invalidateQueries({ queryKey: ['patrol'] })
    },
  })

  const submitMut = useMutation({
    mutationFn: () =>
      apiFetch('/content/submit', {
        method: 'POST',
        body: JSON.stringify({ text: msgText, event_code: msgEvent, district: msgDistrict, source_category: 'Submitted Scam Message' }),
      }),
    onSuccess: (res) => {
      setSubmitRes(res)
      setMsgText('')
      qc.invalidateQueries({ queryKey: ['patrol-feed'] })
      qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    fd.append('event_code', msgEvent)
    fd.append('district', msgDistrict)
    try {
      const res = await apiFetch('/content/upload', { method: 'POST', body: fd })
      setUploadRes(res)
      addNotification({ title: 'Artifact Hashed & Indexed', detail: `${res.evidence_code} (SHA-256 verified)`, severity: 'success' })
    } catch (err: any) {
      addNotification({ title: 'Upload Failed', detail: err.message, severity: 'critical' })
    }
  }

  const runEval = async () => {
    setEvalLoading(true)
    try {
      const res = await apiFetch(`/evaluation/run?budget=${evalBudget}&threshold=50`)
      setEvalData(res)
    } finally {
      setEvalLoading(false)
    }
  }

  const exportCsv = async () => {
    const res = await fetch(`${API_BASE}/content/export`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!res.ok) return
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'kalam_kavalan_redacted_export.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const activePlan = patrol?.active_plan
  const state = patrol?.patrol_state

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">Live Cyber Patrol & Adaptive Planner</h1>
          <p className="text-xs text-kk-muted">
            Control authorized public feed patrols, submit scam messages or documents, and compare Fixed vs Event-Aware Adaptive scheduling.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={state?.status || 'Running'} />
          <button onClick={() => controlMut.mutate('start')} className="kk-btn-primary py-1.5"><Play size={12} /> Start</button>
          <button onClick={() => controlMut.mutate('pause')} className="kk-btn-secondary py-1.5"><Pause size={12} /> Pause</button>
          <button onClick={() => controlMut.mutate('resume')} className="kk-btn-secondary py-1.5"><RefreshCw size={12} /> Resume</button>
          <button onClick={() => controlMut.mutate('stop')} className="kk-btn-secondary py-1.5"><Square size={12} /> Stop</button>
          <button onClick={exportCsv} className="kk-btn-secondary py-1.5"><Download size={12} /> Export CSV</button>
        </div>
      </div>

      {/* Adaptive Plan Comparison & Budget */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="kk-card p-4 lg:col-span-2">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-wide">
                Fixed-Budget Adaptive Allocation ({activePlan?.plan_code})
              </h2>
              <p className="mt-0.5 text-[11px] text-kk-muted">{activePlan?.change_reason}</p>
            </div>
            <button onClick={() => rebalanceMut.mutate()} disabled={rebalanceMut.isPending} className="kk-btn-secondary py-1.5">
              <Plus size={12} /> Rebalance Plan
            </button>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activePlan?.allocations || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="event_code" tick={{ fill: '#94A3B8', fontSize: 9 }} tickFormatter={(v) => String(v).replace('EVT-TN-', '')} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#111E32', border: '1px solid #1E324F', fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="previous_slots" name="Fixed Schedule Slots" fill="#64748B" radius={[3, 3, 0, 0]} />
                <Bar dataKey="slots" name="Adaptive Event-Aware Slots" fill="#2684FF" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 flex flex-wrap gap-4 font-mono text-[11px] text-kk-muted">
            <span>Total Budget: {activePlan?.total_budget} checks</span>
            <span>Baseline Reserved: {activePlan?.baseline_reserved} checks (20%)</span>
            <span>Coverage: {activePlan?.coverage_pct}%</span>
          </div>
        </div>

        {/* Message Submission + Artifact Upload */}
        <div className="kk-card space-y-3 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wide">Intake: Submit Message / Upload Artifact</h2>
          <div className="grid grid-cols-2 gap-2">
            <select value={msgEvent} onChange={(e) => setMsgEvent(e.target.value)} className="kk-input">
              <option value="EVT-TN-PONGAL-2027">Pongal Festival 2027</option>
              <option value="EVT-TN-WELFARE-2027">Welfare Subsidy</option>
              <option value="EVT-TN-ADMISSION-2027">Edu Admissions</option>
              <option value="EVT-TN-FLOOD-2026">Flood Relief</option>
              <option value="EVT-TN-TAX-2027">Property Tax</option>
            </select>
            <input value={msgDistrict} onChange={(e) => setMsgDistrict(e.target.value)} className="kk-input" placeholder="District" />
          </div>
          <textarea
            value={msgText}
            onChange={(e) => setMsgText(e.target.value)}
            rows={3}
            placeholder="Paste Tamil, English, or Tanglish suspicious offer text..."
            className="kk-input"
          />
          <div className="flex gap-2">
            <button onClick={() => submitMut.mutate()} disabled={!msgText.trim() || submitMut.isPending} className="kk-btn-primary flex-1">
              {submitMut.isPending ? 'Analysing...' : 'Analyse & Verify'}
            </button>
            <label className="kk-btn-secondary cursor-pointer">
              <Upload size={13} /> Upload
              <input type="file" onChange={handleUpload} className="hidden" accept=".png,.jpg,.jpeg,.webp,.pdf,.txt,.csv,.json" />
            </label>
          </div>
          {submitRes && (
            <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5 text-[11px]">
              <div className="flex items-center justify-between">
                <span className="font-mono text-kk-accent">{submitRes.content_id}</span>
                <RiskBadge level={submitRes.scoring.risk_level} score={submitRes.scoring.risk_score} />
              </div>
              <div className="mt-1 text-kk-muted">
                Lang: {submitRes.extracted.language_label} | {submitRes.verification.summary}
              </div>
            </div>
          )}
          {uploadRes && (
            <div className="rounded border border-kk-teal/40 bg-kk-teal/10 p-2.5 text-[11px]">
              <div className="font-mono text-kk-teal">{uploadRes.evidence_code}</div>
              <div className="mt-0.5 truncate text-kk-muted">SHA-256: {uploadRes.sha256}</div>
              <div className="mt-0.5 text-kk-muted">OCR: {uploadRes.ocr.method} ({uploadRes.ocr.status})</div>
            </div>
          )}
        </div>
      </div>

      {/* Live Fair Evaluation Runner: Mode A vs Mode B */}
      <div className="kk-card p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wide">
              Fair Pilot Evaluation: Mode A (Fixed) vs Mode B (Event-Aware Adaptive)
            </h2>
            <p className="text-[11px] text-kk-muted">
              Replays the 300-record synthetic dataset (100 Tamil, 100 English, 100 Tanglish) under identical check budget and timestamps.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <label className="font-mono text-[11px] text-kk-muted">Budget:</label>
            <input
              type="number"
              min={30}
              max={300}
              value={evalBudget}
              onChange={(e) => setEvalBudget(Number(e.target.value))}
              className="kk-input w-20 font-mono"
            />
            <button onClick={runEval} disabled={evalLoading} className="kk-btn-primary">
              {evalLoading ? 'Evaluating...' : 'Run Evaluation Replay'}
            </button>
          </div>
        </div>

        {evalData && (
          <div className="mt-4 space-y-4">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div className="rounded border border-kk-border bg-kk-panelAlt p-3">
                <div className="text-[10px] text-kk-muted">Avg Delay Reduction</div>
                <div className="font-mono text-lg font-bold text-kk-teal">
                  {evalData.comparison_delta.avg_delay_reduction_min} min
                </div>
              </div>
              <div className="rounded border border-kk-border bg-kk-panelAlt p-3">
                <div className="text-[10px] text-kk-muted">F1 Score (Fixed → Adaptive)</div>
                <div className="font-mono text-lg font-bold text-kk-accent">
                  {(evalData.mode_a_fixed.f1_score * 100).toFixed(1)}% → {(evalData.mode_b_adaptive.f1_score * 100).toFixed(1)}%
                </div>
              </div>
              <div className="rounded border border-kk-border bg-kk-panelAlt p-3">
                <div className="text-[10px] text-kk-muted">Recall (Fixed → Adaptive)</div>
                <div className="font-mono text-lg font-bold text-emerald-400">
                  {(evalData.mode_a_fixed.recall * 100).toFixed(1)}% → {(evalData.mode_b_adaptive.recall * 100).toFixed(1)}%
                </div>
              </div>
              <div className="rounded border border-kk-border bg-kk-panelAlt p-3">
                <div className="text-[10px] text-kk-muted">Leakage Check</div>
                <div className="font-mono text-sm font-bold text-emerald-400">
                  {evalData.leakage_check.leak_free ? 'PASS (0 overlap)' : 'CHECK'}
                </div>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-kk-border bg-kk-panelAlt text-[10px] uppercase text-kk-muted">
                  <tr>
                    <th className="px-3 py-2">Mode</th>
                    <th className="px-3 py-2">Checks Used</th>
                    <th className="px-3 py-2">Precision</th>
                    <th className="px-3 py-2">Recall</th>
                    <th className="px-3 py-2">F1</th>
                    <th className="px-3 py-2">FPR</th>
                    <th className="px-3 py-2">Missed Rate</th>
                    <th className="px-3 py-2">Avg Delay</th>
                    <th className="px-3 py-2">Median Delay</th>
                    <th className="px-3 py-2">Review Load</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-kk-border font-mono text-[11px]">
                  {[
                    { label: 'Mode A — Fixed', d: evalData.mode_a_fixed },
                    { label: 'Mode B — Adaptive', d: evalData.mode_b_adaptive },
                  ].map((row) => (
                    <tr key={row.label}>
                      <td className="px-3 py-2 font-sans font-semibold">{row.label}</td>
                      <td className="px-3 py-2">{row.d.checks_used}/{row.d.budget_limit}</td>
                      <td className="px-3 py-2">{(row.d.precision * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2">{(row.d.recall * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2">{(row.d.f1_score * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2">{(row.d.false_positive_rate * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2">{(row.d.missed_threat_rate * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2">{row.d.avg_detection_delay_min}m</td>
                      <td className="px-3 py-2">{row.d.median_detection_delay_min}m</td>
                      <td className="px-3 py-2">{row.d.review_workload_minutes}m</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Scheduled & Active Tasks */}
      <div className="kk-card overflow-hidden">
        <div className="border-b border-kk-border px-4 py-3 text-xs font-semibold uppercase tracking-wide">
          Patrol Task History ({patrol?.tasks?.length || 0})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-kk-border bg-kk-panelAlt text-[10px] uppercase text-kk-muted">
              <tr>
                <th className="px-3 py-2">Task ID</th>
                <th className="px-3 py-2">Event</th>
                <th className="px-3 py-2">Source</th>
                <th className="px-3 py-2">Priority</th>
                <th className="px-3 py-2">Checks</th>
                <th className="px-3 py-2">Interval</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Rationale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-kk-border">
              {(patrol?.tasks || []).map((t: any) => (
                <tr key={t.task_code}>
                  <td className="px-3 py-2 font-mono text-[11px] text-kk-accent">{t.task_code}</td>
                  <td className="px-3 py-2 font-mono text-[11px]">{t.event_code}</td>
                  <td className="px-3 py-2">{t.source_name}</td>
                  <td className="px-3 py-2"><RiskBadge level={t.priority} /></td>
                  <td className="px-3 py-2 font-mono">{t.checks_completed}/{t.checks_allocated}</td>
                  <td className="px-3 py-2 font-mono">{t.interval_minutes}m</td>
                  <td className="px-3 py-2"><StatusBadge status={t.status} /></td>
                  <td className="max-w-[240px] truncate px-3 py-2 text-kk-muted">{t.rationale}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Live Feed Preview */}
      <div className="kk-card overflow-hidden">
        <div className="border-b border-kk-border px-4 py-3 text-xs font-semibold uppercase tracking-wide">
          Recent Monitored Records
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-kk-border bg-kk-panelAlt text-[10px] uppercase text-kk-muted">
              <tr>
                <th className="px-3 py-2">Content ID</th>
                <th className="px-3 py-2">Source</th>
                <th className="px-3 py-2">Lang</th>
                <th className="px-3 py-2">Category</th>
                <th className="px-3 py-2">Risk</th>
                <th className="px-3 py-2">Verification</th>
                <th className="px-3 py-2">Agent</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-kk-border">
              {(feed?.items || []).map((c: any) => (
                <tr key={c.content_id}>
                  <td className="px-3 py-2 font-mono text-[11px] text-kk-accent">{c.content_id}</td>
                  <td className="px-3 py-2 text-kk-muted">{c.source_category}</td>
                  <td className="px-3 py-2">{c.language_label}</td>
                  <td className="px-3 py-2">{c.detected_fraud_category}</td>
                  <td className="px-3 py-2"><RiskBadge level={c.risk_level} score={c.risk_score} /></td>
                  <td className="px-3 py-2"><StatusBadge status={c.verification_status} /></td>
                  <td className="px-3 py-2 font-mono text-[11px]">{c.assigned_agent}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
