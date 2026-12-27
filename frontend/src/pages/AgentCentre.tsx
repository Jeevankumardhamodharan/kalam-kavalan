import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Bot, CheckCircle2, Play, RotateCcw } from 'lucide-react'
import { apiFetch } from '../api'
import { useAppStore } from '../store'
import { ErrorPanel, LoadingSkeleton, StatusBadge } from '../components/Shared'

export const AgentCentre: React.FC = () => {
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { lastDemoResult, setLastDemoResult, addNotification } = useAppStore()
  const [running, setRunning] = useState(false)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['agents'],
    queryFn: () => apiFetch('/agents'),
    refetchInterval: 15000,
  })

  const runDemo = async () => {
    setRunning(true)
    try {
      const res = await apiFetch('/demo/run', { method: 'POST' })
      setLastDemoResult(res)
      qc.invalidateQueries({ queryKey: ['agents'] })
      qc.invalidateQueries({ queryKey: ['alerts'] })
      qc.invalidateQueries({ queryKey: ['reports'] })
      addNotification({ title: `LangGraph Run ${res.run_id}`, detail: `All 10 agents completed. Alert ${res.alert_code} ready for review.`, severity: 'success' })
    } catch (e: any) {
      addNotification({ title: 'Demo Failed', detail: e.message, severity: 'critical' })
    } finally {
      setRunning(false)
    }
  }

  const resetDemo = async () => {
    await apiFetch('/demo/reset', { method: 'POST' })
    setLastDemoResult(null)
    qc.invalidateQueries({ queryKey: ['agents'] })
    addNotification({ title: 'Demonstration Reset', detail: 'State cleared for replay.', severity: 'info' })
  }

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const agents = data?.agents || []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">AI Agent Centre — LangGraph Orchestration</h1>
          <p className="text-xs text-kk-muted">
            Provider: <span className="font-mono text-kk-teal">{data?.provider?.active_provider}</span> • NLP: <span className="font-mono text-kk-accent">{data?.nlp?.mode}</span> • Human approval gate enforced on all alerts and outreach.
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={runDemo} disabled={running} className="kk-btn-primary">
            <Play size={13} /> {running ? 'Executing 10 Agents...' : 'Run Flagship Demonstration'}
          </button>
          <button onClick={resetDemo} className="kk-btn-secondary">
            <RotateCcw size={13} /> Reset
          </button>
        </div>
      </div>

      {/* Flagship Demonstration Outcome Banner */}
      {lastDemoResult && (
        <div className="kk-card space-y-3 border-kk-teal/50 bg-kk-teal/5 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-kk-teal">
              <CheckCircle2 size={16} /> Flagship Demonstration Completed — Run {lastDemoResult.run_id}
            </div>
            <div className="flex flex-wrap gap-2">
              <button onClick={() => navigate('/review')} className="kk-btn-primary py-1.5">
                Open Alert {lastDemoResult.alert_code}
              </button>
              <button onClick={() => navigate('/campaigns')} className="kk-btn-secondary py-1.5">
                View Campaign Graph
              </button>
              <button onClick={() => navigate('/reports')} className="kk-btn-secondary py-1.5">
                Download Report {lastDemoResult.report_code}
              </button>
              <button onClick={() => navigate('/awareness')} className="kk-btn-secondary py-1.5">
                Tamil Awareness Draft
              </button>
            </div>
          </div>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2 lg:grid-cols-5">
            {(lastDemoResult.steps || []).map((st: any) => (
              <div key={st.agent_id} className="rounded border border-kk-border bg-kk-panel p-2.5 text-[11px]">
                <div className="flex items-center justify-between font-mono text-[10px]">
                  <span className="text-kk-accent">{st.agent_id}</span>
                  <span className="text-emerald-400">{st.duration_ms.toFixed(1)}ms</span>
                </div>
                <div className="mt-0.5 font-semibold text-kk-text">{st.agent_name}</div>
                <div className="mt-1 text-[10px] text-kk-muted">{st.output_summary}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 10 Agent Cards */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {agents.map((a: any) => (
          <div key={a.agent_id} className="kk-card space-y-2 p-4">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bot size={16} className="text-kk-accent" />
                <div>
                  <div className="font-mono text-[10px] text-kk-accent">{a.agent_id} • {a.stage}</div>
                  <div className="text-sm font-semibold">{a.name}</div>
                </div>
              </div>
              <StatusBadge status={a.status} />
            </div>
            <p className="text-[11px] text-kk-muted">{a.role}</p>
            <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5 text-[11px]">
              <div className="font-semibold text-kk-text">Last Task: {a.current_task}</div>
              {a.output_summary && <div className="mt-0.5 text-kk-muted">{a.output_summary}</div>}
              <div className="mt-1.5 flex flex-wrap gap-3 font-mono text-[10px] text-kk-muted">
                <span>Duration: {a.execution_duration_ms?.toFixed(2)} ms</span>
                <span>Retries: {a.retry_count}</span>
                <span>Refs: {(a.evidence_refs || []).slice(0, 2).join(', ') || 'None'}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
