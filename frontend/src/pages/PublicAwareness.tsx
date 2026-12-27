import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Plus, X } from 'lucide-react'
import { apiFetch } from '../api'
import { useAppStore } from '../store'
import { ErrorPanel, LoadingSkeleton, StatusBadge } from '../components/Shared'

export const PublicAwareness: React.FC = () => {
  const qc = useQueryClient()
  const addNotification = useAppStore((s) => s.addNotification)
  const [lang, setLang] = useState('ta')
  const [eventCode, setEventCode] = useState('EVT-TN-PONGAL-2027')
  const [topic, setTopic] = useState('')

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['awareness'],
    queryFn: () => apiFetch('/awareness'),
  })

  const genMut = useMutation({
    mutationFn: () =>
      apiFetch('/awareness/generate', {
        method: 'POST',
        body: JSON.stringify({ event_code: eventCode, language: lang, custom_topic: topic }),
      }),
    onSuccess: () => {
      setTopic('')
      qc.invalidateQueries({ queryKey: ['awareness'] })
    },
  })

  const approveMut = useMutation({
    mutationFn: ({ code, status }: { code: string; status: string }) =>
      apiFetch(`/awareness/${code}/approval`, {
        method: 'POST',
        body: JSON.stringify({ status }),
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['awareness'] })
      addNotification({ title: `Draft ${res.draft_code}`, detail: `Status updated: ${res.approval_status}`, severity: 'success' })
    },
    onError: (e: any) => addNotification({ title: 'Approval Restricted', detail: e.message, severity: 'warning' }),
  })

  if (isLoading) return <LoadingSkeleton rows={5} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">Public Awareness Generator</h1>
        <p className="text-xs text-kk-muted">
          Prepares preventive warnings in Tamil, English, and Tanglish (short warning, advisory, social draft, SMS).
          Mandatory supervisor approval enforced — nothing is published automatically.
        </p>
      </div>

      <div className="kk-card grid grid-cols-1 gap-2 p-4 md:grid-cols-4">
        <select value={lang} onChange={(e) => setLang(e.target.value)} className="kk-input">
          <option value="ta">Tamil (ta)</option>
          <option value="en">English (en)</option>
          <option value="ta-en">Tanglish (ta-en)</option>
        </select>
        <select value={eventCode} onChange={(e) => setEventCode(e.target.value)} className="kk-input">
          <option value="EVT-TN-PONGAL-2027">Pongal Festival 2027</option>
          <option value="EVT-TN-WELFARE-2027">Welfare Subsidy</option>
          <option value="EVT-TN-FLOOD-2026">Flood Relief</option>
          <option value="EVT-TN-ADMISSION-2027">Edu Admissions</option>
        </select>
        <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="Custom advisory topic (optional)" className="kk-input" />
        <button onClick={() => genMut.mutate()} disabled={genMut.isPending} className="kk-btn-primary">
          <Plus size={13} /> Generate Draft
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {(data?.drafts || []).map((d: any) => (
          <div key={d.draft_code} className="kk-card space-y-3 p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2 font-mono text-[10px]">
                  <span className="text-kk-accent">{d.draft_code}</span>
                  <span className="rounded bg-kk-teal/15 px-1.5 py-0.5 text-kk-teal">{d.language_label}</span>
                </div>
                <h3 className="mt-1 text-sm font-semibold">{d.title}</h3>
              </div>
              <StatusBadge status={d.approval_status} />
            </div>

            <div className="space-y-2 text-xs">
              <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
                <div className="text-[10px] font-semibold uppercase text-kk-muted">Short Warning</div>
                <p className="mt-1">{d.short_warning}</p>
              </div>
              <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
                <div className="text-[10px] font-semibold uppercase text-kk-muted">Detailed Advisory</div>
                <p className="mt-1 leading-relaxed">{d.detailed_advisory}</p>
              </div>
              <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
                <div className="text-[10px] font-semibold uppercase text-kk-muted">SMS-Compatible Warning</div>
                <p className="mt-1 font-mono text-[11px]">{d.sms_warning}</p>
              </div>
            </div>

            <div className="flex items-center justify-between border-t border-kk-border pt-2">
              <span className="font-mono text-[10px] text-kk-muted">
                {d.approved_by ? `Reviewed by ${d.approved_by}` : 'Awaiting Supervisor Approval'}
              </span>
              <div className="flex gap-2">
                <button
                  onClick={() => approveMut.mutate({ code: d.draft_code, status: 'Approved for Outreach' })}
                  className="kk-btn-secondary border-emerald-500/40 py-1 text-emerald-300"
                >
                  <Check size={12} /> Approve
                </button>
                <button
                  onClick={() => approveMut.mutate({ code: d.draft_code, status: 'Rejected' })}
                  className="kk-btn-secondary border-red-500/40 py-1 text-red-300"
                >
                  <X size={12} /> Reject
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
