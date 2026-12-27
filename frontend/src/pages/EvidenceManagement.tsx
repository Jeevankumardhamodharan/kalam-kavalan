import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ShieldCheck } from 'lucide-react'
import { apiFetch } from '../api'
import { useAppStore } from '../store'
import { ErrorPanel, LoadingSkeleton, StatusBadge } from '../components/Shared'

export const EvidenceManagement: React.FC = () => {
  const qc = useQueryClient()
  const addNotification = useAppStore((s) => s.addNotification)
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<any | null>(null)
  const [note, setNote] = useState('')
  const [verifyResult, setVerifyResult] = useState<any | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['evidence', search],
    queryFn: () => apiFetch(`/evidence${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  })

  const annotateMut = useMutation({
    mutationFn: () =>
      apiFetch(`/evidence/${selected.evidence_code}/annotate`, {
        method: 'POST',
        body: JSON.stringify({ note }),
      }),
    onSuccess: (res) => {
      setNote('')
      setSelected({ ...selected, version: res.version, officer_annotations: res.annotations })
      qc.invalidateQueries({ queryKey: ['evidence'] })
      addNotification({ title: 'Evidence Annotated', detail: `${selected.evidence_code} updated to v${res.version}`, severity: 'success' })
    },
  })

  const checkIntegrity = async (code: string) => {
    const res = await apiFetch(`/evidence/${code}/verify-hash`, { method: 'POST' })
    setVerifyResult(res)
  }

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const items = data?.items || []
  const active = selected || items[0]

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold">Evidence Management & Integrity Verification</h1>
          <p className="text-xs text-kk-muted">
            Cryptographic SHA-256 integrity hashing, redacted previews, versioned annotations, and retention tracking.
          </p>
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search evidence or alert ID..." className="kk-input w-64" />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="kk-card max-h-[560px] space-y-2 overflow-y-auto p-3">
          {items.map((ev: any) => (
            <button
              key={ev.evidence_code}
              onClick={() => { setSelected(ev); setVerifyResult(null) }}
              className={`w-full rounded border p-2.5 text-left transition ${
                active?.evidence_code === ev.evidence_code ? 'border-kk-accent bg-kk-accent/10' : 'border-kk-border bg-kk-panelAlt'
              }`}
            >
              <div className="flex items-center justify-between font-mono text-[10px]">
                <span className="text-kk-accent">{ev.evidence_code}</span>
                <span>v{ev.version}</span>
              </div>
              <div className="mt-0.5 text-xs font-medium">{ev.content_type}</div>
              <div className="mt-0.5 truncate font-mono text-[10px] text-kk-muted">Alert: {ev.alert_code || 'Unlinked'}</div>
            </button>
          ))}
        </div>

        <div className="kk-card space-y-4 p-4 lg:col-span-2">
          {active ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-kk-border pb-3">
                <div>
                  <div className="font-mono text-xs text-kk-accent">{active.evidence_code}</div>
                  <h2 className="text-base font-semibold">{active.source_reference}</h2>
                  <div className="font-mono text-[10px] text-kk-muted">
                    Collected: {active.collected_at?.slice(0, 19).replace('T', ' ')} • Retention: {active.retention_status}
                  </div>
                </div>
                <button onClick={() => checkIntegrity(active.evidence_code)} className="kk-btn-primary">
                  <ShieldCheck size={13} /> Verify SHA-256 Hash
                </button>
              </div>

              <div className="rounded border border-kk-border bg-kk-panelAlt p-3 font-mono text-[11px]">
                <span className="text-kk-muted">Stored SHA-256: </span>
                <span className="break-all text-kk-teal">{active.integrity_hash_sha256}</span>
              </div>

              {verifyResult && verifyResult.evidence_code === active.evidence_code && (
                <div className={`flex items-center gap-2 rounded border p-2.5 text-xs ${verifyResult.intact ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300' : 'border-red-500/40 bg-red-500/10 text-red-300'}`}>
                  <CheckCircle2 size={15} />
                  <span>{verifyResult.intact ? 'INTEGRITY VERIFIED: Computed SHA-256 matches sealed record.' : 'HASH MISMATCH DETECTED!'}</span>
                </div>
              )}

              <div>
                <div className="mb-1 text-[10px] font-semibold uppercase text-kk-muted">Extracted Text (Redacted Preview)</div>
                <div className="rounded border border-kk-border bg-kk-panelAlt p-3 text-xs leading-relaxed">
                  {active.extracted_text}
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-[10px] font-semibold uppercase text-kk-muted">Officer Annotations (v{active.version})</div>
                {(active.officer_annotations || []).map((a: any, i: number) => (
                  <div key={i} className="rounded border border-kk-border bg-kk-panelAlt px-3 py-2 text-xs">
                    <span className="font-semibold text-kk-text">{a.author}: </span>
                    <span className="text-kk-muted">{a.note}</span>
                  </div>
                ))}
                <div className="flex gap-2">
                  <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add officer annotation..." className="kk-input" />
                  <button onClick={() => annotateMut.mutate()} disabled={!note.trim()} className="kk-btn-secondary">Add</button>
                </div>
              </div>

              <div>
                <div className="mb-1 flex items-center justify-between text-[10px] font-semibold uppercase text-kk-muted">
                  <span>Retention & Access Log</span>
                  <StatusBadge status={active.retention_status} />
                </div>
                <div className="max-h-32 space-y-1 overflow-y-auto font-mono text-[10px] text-kk-muted">
                  {(active.access_history || []).map((h: any, i: number) => (
                    <div key={i}>{h.ts?.slice(0, 19)} — {h.actor}: {h.action}</div>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="text-xs text-kk-muted">Select an evidence record to inspect.</div>
          )}
        </div>
      </div>
    </div>
  )
}
