import React, { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Background, Controls, Edge, MiniMap, Node, ReactFlow } from '@xyflow/react'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, RiskBadge, StatusBadge } from '../components/Shared'

const NODE_COLORS: Record<string, string> = {
  event: '#2684FF',
  content: '#14B8A6',
  payment: '#EF4444',
  notice: '#22C55E',
  category: '#F59E0B',
  evidence: '#8B5CF6',
}

export const CampaignIntelligence: React.FC = () => {
  const { data: listData, isLoading, error, refetch } = useQuery({
    queryKey: ['campaigns'],
    queryFn: () => apiFetch('/campaigns'),
  })

  const campaigns = listData?.campaigns || []
  const [selectedCode, setSelectedCode] = useState<string>('CMP-FLAGSHIP-PONGAL99')
  const activeCode = selectedCode || campaigns[0]?.campaign_code

  const { data: graphData } = useQuery({
    queryKey: ['campaign-graph', activeCode],
    queryFn: () => apiFetch(`/campaigns/${activeCode}/graph`),
    enabled: Boolean(activeCode),
  })

  const { nodes, edges } = useMemo(() => {
    const rawNodes = graphData?.nodes || []
    const rawEdges = graphData?.edges || []
    // Lay out deterministically by node type columns
    const cols: Record<string, number> = { content: 0, event: 1, payment: 1, category: 2, notice: 2, evidence: 2 }
    const yTrack: Record<number, number> = {}
    const rfNodes: Node[] = rawNodes.map((n: any) => {
      const col = cols[n.type] ?? 1
      const row = yTrack[col] || 0
      yTrack[col] = row + 1
      const borderColor = NODE_COLORS[n.type] || '#64748B'
      return {
        id: n.id,
        position: { x: 40 + col * 270, y: 40 + row * 92 },
        data: { label: `${n.type.toUpperCase()}\n${n.label}` },
        style: {
          background: '#111E32',
          color: '#F1F5F9',
          border: `1.5px solid ${borderColor}`,
          borderRadius: 8,
          padding: 10,
          fontSize: 10,
          width: 215,
          whiteSpace: 'pre-line',
          fontFamily: 'JetBrains Mono, monospace',
        },
      }
    })
    const rfEdges: Edge[] = rawEdges.map((e: any) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.relation.replace(/_/g, ' '),
      animated: e.relation.includes('conflict'),
      style: { stroke: e.relation.includes('conflict') ? '#EF4444' : '#64748B', strokeWidth: 1.5 },
      labelStyle: { fill: '#94A3B8', fontSize: 9 },
      labelBgStyle: { fill: '#08111F', fillOpacity: 0.85 },
    }))
    return { nodes: rfNodes, edges: rfEdges }
  }, [graphData])

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">Campaign Intelligence & Correlation Graph</h1>
        <p className="text-xs text-kk-muted">
          Correlates semantically related claims across Tamil, English, and Tanglish using privacy-preserving payment hashes.
          Focuses strictly on content and evidence — never creates personal suspect profiles.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Campaign list */}
        <div className="kk-card max-h-[540px] space-y-2 overflow-y-auto p-3">
          <div className="px-1 text-[11px] font-semibold uppercase tracking-wide text-kk-muted">
            Correlated Campaign Clusters ({campaigns.length})
          </div>
          {campaigns.map((c: any) => (
            <button
              key={c.campaign_code}
              onClick={() => setSelectedCode(c.campaign_code)}
              className={`w-full rounded border p-2.5 text-left transition ${
                activeCode === c.campaign_code
                  ? 'border-kk-accent bg-kk-accent/10'
                  : 'border-kk-border bg-kk-panelAlt hover:border-kk-accent/50'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[10px] text-kk-accent">{c.campaign_code}</span>
                <RiskBadge level={c.peak_risk_score >= 75 ? 'Critical' : 'High'} score={c.peak_risk_score} />
              </div>
              <div className="mt-1 text-xs font-semibold text-kk-text">{c.title}</div>
              <div className="mt-1 flex flex-wrap items-center gap-1.5 font-mono text-[10px] text-kk-muted">
                <span>{(c.languages || []).join(' + ')}</span>
                <span>• {c.record_count} variants</span>
              </div>
            </button>
          ))}
        </div>

        {/* React Flow Interactive Graph */}
        <div className="kk-card flex h-[540px] flex-col overflow-hidden lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-kk-border px-4 py-2.5">
            <div>
              <div className="text-xs font-semibold">{graphData?.campaign?.title || 'Select a campaign'}</div>
              <div className="font-mono text-[10px] text-kk-muted">
                Anon Payment Hash: {graphData?.campaign?.payment_ref_hash || 'N/A'}
              </div>
            </div>
            <div className="flex flex-wrap gap-2 text-[9px] uppercase">
              {Object.entries(NODE_COLORS).map(([k, color]) => (
                <span key={k} className="inline-flex items-center gap-1 text-kk-muted">
                  <span className="h-2 w-2 rounded-full" style={{ background: color }} /> {k}
                </span>
              ))}
            </div>
          </div>
          <div className="flex-1 bg-[#08111F]">
            <ReactFlow nodes={nodes} edges={edges} fitView>
              <Background color="#1E324F" gap={20} />
              <Controls />
              <MiniMap nodeColor={() => '#2684FF'} maskColor="rgba(8,17,31,0.75)" />
            </ReactFlow>
          </div>
        </div>
      </div>

      {/* Campaign Evolution Timeline */}
      <div className="kk-card p-4">
        <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide">
          Campaign Evolution Across Languages & Variants
        </h2>
        <div className="space-y-2">
          {(graphData?.timeline_variants || []).map((v: any) => (
            <div key={v.content_id} className="flex flex-wrap items-center justify-between gap-3 rounded border border-kk-border bg-kk-panelAlt p-3">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 font-mono text-[10px]">
                  <span className="text-kk-accent">{v.content_id}</span>
                  <span className="rounded bg-kk-teal/15 px-1.5 py-0.5 text-kk-teal">{v.language_label}</span>
                  <span className="text-kk-muted">{v.district}</span>
                  <span className="text-kk-muted">{v.timestamp?.slice(0, 16).replace('T', ' ')}</span>
                </div>
                <p className="mt-1 text-xs text-kk-text">{v.preview}</p>
              </div>
              <div className="flex items-center gap-2">
                <RiskBadge level={v.risk_level} score={v.risk_score} />
                <StatusBadge status={v.verification_status} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
