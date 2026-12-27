import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Search, X } from 'lucide-react'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, RiskBadge, StatusBadge } from '../components/Shared'

export const ThreatIntelligence: React.FC = () => {
  const [params] = useSearchParams()
  const [search, setSearch] = useState(params.get('q') || '')
  const [language, setLanguage] = useState('')
  const [riskLevel, setRiskLevel] = useState(params.get('risk') || '')
  const [verification, setVerification] = useState('')
  const [sortBy, setSortBy] = useState('risk_score')
  const [page, setPage] = useState(1)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const queryStr = new URLSearchParams({
    ...(search ? { search } : {}),
    ...(language ? { language } : {}),
    ...(riskLevel ? { risk_level: riskLevel } : {}),
    ...(verification ? { verification_status: verification } : {}),
    sort_by: sortBy,
    sort_dir: 'desc',
    page: String(page),
    page_size: '20',
  }).toString()

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['content-list', queryStr],
    queryFn: () => apiFetch(`/content?${queryStr}`),
  })

  const { data: detail } = useQuery({
    queryKey: ['content-detail', selectedId],
    queryFn: () => apiFetch(`/content/${selectedId}/detail`),
    enabled: Boolean(selectedId),
  })

  if (isLoading) return <LoadingSkeleton rows={8} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const items = data?.items || []
  const total = data?.total || 0
  const totalPages = Math.max(1, Math.ceil(total / 20))

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">Threat Intelligence & Explainable Scoring</h1>
        <p className="text-xs text-kk-muted">
          Inspect multilingual records (Tamil, English, Tanglish), verification outcomes, and exact additive risk-score breakdowns.
          High scores trigger review — never automatic accusation.
        </p>
      </div>

      {/* Filters */}
      <div className="kk-card grid grid-cols-1 gap-2 p-3 md:grid-cols-5">
        <div className="relative md:col-span-2">
          <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-kk-muted" />
          <input
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1) }}
            placeholder="Search content ID, text, event, district..."
            className="kk-input pl-8"
          />
        </div>
        <select value={language} onChange={(e) => { setLanguage(e.target.value); setPage(1) }} className="kk-input">
          <option value="">All Languages</option>
          <option value="ta">Tamil (ta)</option>
          <option value="en">English (en)</option>
          <option value="ta-en">Tanglish (ta-en)</option>
        </select>
        <select value={riskLevel} onChange={(e) => { setRiskLevel(e.target.value); setPage(1) }} className="kk-input">
          <option value="">All Risk Bands</option>
          <option value="Critical">Critical (75-100)</option>
          <option value="High">High (50-74)</option>
          <option value="Moderate">Moderate (25-49)</option>
          <option value="Low">Low (0-24)</option>
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="kk-input">
          <option value="risk_score">Sort: Highest Risk</option>
          <option value="observed_at">Sort: Latest Timestamp</option>
          <option value="language">Sort: Language</option>
        </select>
      </div>

      {/* Table */}
      <div className="kk-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-kk-border bg-kk-panelAlt text-[10px] uppercase text-kk-muted">
              <tr>
                <th className="px-3 py-2">Content ID</th>
                <th className="px-3 py-2">Lang</th>
                <th className="px-3 py-2">Event</th>
                <th className="px-3 py-2">District</th>
                <th className="px-3 py-2">Excerpt (PII Masked)</th>
                <th className="px-3 py-2">Risk</th>
                <th className="px-3 py-2">Conf</th>
                <th className="px-3 py-2">Verification</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-kk-border">
              {items.map((c: any) => (
                <tr key={c.content_id} onClick={() => setSelectedId(c.content_id)} className="cursor-pointer hover:bg-kk-panelAlt">
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] text-kk-accent">
                    {c.content_id}
                    {c.is_flagship && <span className="ml-1 rounded bg-red-500/20 px-1 text-[9px] text-red-300">DEMO</span>}
                  </td>
                  <td className="px-3 py-2">{c.language_label}</td>
                  <td className="max-w-[140px] truncate px-3 py-2">{c.event_name}</td>
                  <td className="px-3 py-2 text-kk-muted">{c.district}</td>
                  <td className="max-w-[260px] truncate px-3 py-2 text-kk-muted">{c.preview}</td>
                  <td className="whitespace-nowrap px-3 py-2"><RiskBadge level={c.risk_level} score={c.risk_score} /></td>
                  <td className="px-3 py-2 font-mono text-[11px]">{(c.confidence * 100).toFixed(0)}%</td>
                  <td className="whitespace-nowrap px-3 py-2"><StatusBadge status={c.verification_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between border-t border-kk-border px-4 py-2 text-xs text-kk-muted">
          <span>Showing {items.length} of {total} records</span>
          <div className="flex items-center gap-2">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="kk-btn-secondary p-1"><ChevronLeft size={14} /></button>
            <span className="font-mono">Page {page} / {totalPages}</span>
            <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="kk-btn-secondary p-1"><ChevronRight size={14} /></button>
          </div>
        </div>
      </div>

      {/* Explainability Drawer Modal */}
      {selectedId && detail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4">
          <div className="kk-card max-h-[90vh] w-full max-w-3xl space-y-4 overflow-y-auto p-5">
            <div className="flex items-start justify-between">
              <div>
                <div className="font-mono text-xs text-kk-accent">{detail.content.content_id}</div>
                <h2 className="text-base font-semibold">Explainable Risk & Verification Breakdown</h2>
              </div>
              <button onClick={() => setSelectedId(null)} className="text-kk-muted hover:text-kk-text"><X size={18} /></button>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="rounded border border-kk-border bg-kk-panelAlt p-3">
                <div className="mb-1 text-[10px] font-semibold uppercase text-kk-muted">Submitted Claim ({detail.content.language_label})</div>
                <p className="text-xs leading-relaxed text-kk-text">{detail.content.sanitized_text}</p>
                <div className="mt-2 font-mono text-[10px] text-kk-muted">
                  Pay Hash: {detail.content.payment_ref_hash || 'None'}
                </div>
              </div>
              <div className="rounded border border-kk-teal/40 bg-kk-teal/5 p-3">
                <div className="mb-1 text-[10px] font-semibold uppercase text-kk-teal">Official Notice In Force</div>
                {detail.official_notice ? (
                  <>
                    <div className="font-mono text-[11px] font-semibold">{detail.official_notice.reference_code}</div>
                    <p className="mt-1 text-xs leading-relaxed text-kk-text">{detail.official_notice.notice_text}</p>
                    <div className="mt-2 font-mono text-[10px] text-kk-muted">
                      Prescribed Fee: ₹{detail.official_notice.official_fee} • Version v{detail.official_notice.version}
                    </div>
                  </>
                ) : (
                  <p className="text-xs text-amber-300">No matching official notice found for this timestamp. Held as Unverified.</p>
                )}
              </div>
            </div>

            {detail.threat_assessment && (
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <RiskBadge level={detail.threat_assessment.risk_level} score={detail.threat_assessment.risk_score} />
                    <span className="font-mono text-xs text-kk-muted">
                      Model Confidence: {(detail.threat_assessment.confidence * 100).toFixed(0)}% (separate metric)
                    </span>
                  </div>
                  {detail.threat_assessment.is_anomaly && (
                    <span className="rounded border border-red-500/40 bg-red-500/15 px-2 py-0.5 font-mono text-[10px] text-red-300">
                      IsolationForest Anomaly ({detail.threat_assessment.anomaly_score})
                    </span>
                  )}
                </div>

                <div className="space-y-1.5">
                  {(detail.threat_assessment.breakdown || []).map((b: any) => (
                    <div key={b.factor} className="rounded border border-kk-border bg-kk-panelAlt px-3 py-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium">{b.factor}</span>
                        <span className="font-mono text-kk-accent">+{b.contribution.toFixed(1)} / {b.max.toFixed(0)}</span>
                      </div>
                      <div className="mt-1 h-1.5 w-full overflow-hidden rounded bg-kk-border">
                        <div className="h-full bg-kk-accent" style={{ width: `${Math.min(100, (b.contribution / b.max) * 100)}%` }} />
                      </div>
                      <div className="mt-1 text-[10px] text-kk-muted">{b.detail}</div>
                    </div>
                  ))}
                </div>
                <p className="text-[10px] text-amber-300/90">{detail.threat_assessment.prototype_notice}</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
