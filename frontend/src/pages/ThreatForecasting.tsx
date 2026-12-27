import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Info } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, RiskBadge } from '../components/Shared'

export const ThreatForecasting: React.FC = () => {
  const [horizon, setHorizon] = useState<number>(7)
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['forecasts', horizon],
    queryFn: () => apiFetch(`/forecasts?horizon=${horizon}`),
  })

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const forecasts = data?.forecasts || []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">Threat Forecasting & Risk Outlook</h1>
          <p className="text-xs text-kk-muted">
            Forward-looking event risk horizons across Low, Moderate, High, and Critical bands.
          </p>
        </div>
        <div className="flex overflow-hidden rounded border border-kk-border text-xs">
          {[7, 15, 30].map((d) => (
            <button
              key={d}
              onClick={() => setHorizon(d)}
              className={`px-3 py-1.5 font-mono ${horizon === d ? 'bg-kk-accent text-white' : 'bg-kk-panelAlt text-kk-muted'}`}
            >
              Next {d} Days
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-start gap-2 rounded border border-kk-accent/30 bg-kk-accent/10 px-3 py-2 text-xs text-blue-200">
        <Info size={15} className="mt-0.5 shrink-0 text-kk-accent" />
        <span>{data?.method_banner}</span>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="kk-card p-4">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide">
            Event Risk Outlook ({horizon}-Day Horizon)
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={forecasts} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis type="category" dataKey="event_name" width={150} tick={{ fill: '#94A3B8', fontSize: 9.5 }} />
                <Tooltip contentStyle={{ background: '#111E32', border: '1px solid #1E324F', fontSize: 11 }} />
                <Bar dataKey="risk_score" name="Assessed Risk Score" radius={[0, 3, 3, 0]}>
                  {forecasts.map((f: any, idx: number) => (
                    <Cell
                      key={idx}
                      fill={f.risk_score >= 75 ? '#EF4444' : f.risk_score >= 50 ? '#F59E0B' : '#14B8A6'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="kk-card p-4">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide">
            District-Level Aggregated Average Risk
          </h2>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(data?.district_observations || []).slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="district" tick={{ fill: '#94A3B8', fontSize: 9 }} angle={-25} textAnchor="end" height={45} />
                <YAxis domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <Tooltip contentStyle={{ background: '#111E32', border: '1px solid #1E324F', fontSize: 11 }} />
                <Bar dataKey="avg_risk" name="Avg Risk Score" fill="#2684FF" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {forecasts.map((f: any) => (
          <div key={f.id} className="kk-card space-y-2 p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="font-mono text-[10px] text-kk-accent">{f.event_code}</div>
                <div className="text-sm font-semibold">{f.event_name}</div>
                <div className="text-[11px] text-kk-muted">
                  Focus district: {f.district} • Method: {f.method}
                </div>
              </div>
              <RiskBadge level={f.risk_level} score={f.risk_score} />
            </div>
            <div className="flex flex-wrap gap-1">
              {(f.contributing_factors || []).map((cf: string) => (
                <span key={cf} className="rounded border border-kk-border bg-kk-panelAlt px-2 py-0.5 text-[10px] text-kk-muted">
                  {cf}
                </span>
              ))}
            </div>
            <div className="flex items-center justify-between border-t border-kk-border pt-2 font-mono text-[10px] text-kk-muted">
              <span>Observations: {f.supporting_observations}</span>
              <span>Confidence: {(f.confidence * 100).toFixed(0)}%</span>
              <span>Priority: {f.recommended_priority}</span>
            </div>
            <p className="text-[10px] text-amber-300/90">{f.uncertainty_note}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
