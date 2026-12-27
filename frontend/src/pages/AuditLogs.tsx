import React, { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, StatusBadge } from '../components/Shared'

export const AuditLogs: React.FC = () => {
  const [action, setAction] = useState('')
  const [actor, setActor] = useState('')

  const qs = new URLSearchParams({
    ...(action ? { action } : {}),
    ...(actor ? { actor } : {}),
    page_size: '60',
  }).toString()

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['audit', qs],
    queryFn: () => apiFetch(`/audit-logs?${qs}`),
  })

  if (isLoading) return <LoadingSkeleton rows={8} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold">Audit Logs & Governance Trail</h1>
          <p className="text-xs text-kk-muted">
            Immutable operational log of authentication, patrol controls, officer decisions, approvals, exports, and configuration changes.
          </p>
        </div>
        <div className="flex gap-2">
          <input value={action} onChange={(e) => setAction(e.target.value)} placeholder="Filter action..." className="kk-input w-44" />
          <input value={actor} onChange={(e) => setActor(e.target.value)} placeholder="Filter actor..." className="kk-input w-36" />
        </div>
      </div>

      <div className="kk-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-kk-border bg-kk-panelAlt text-[10px] uppercase text-kk-muted">
              <tr>
                <th className="px-3 py-2">Timestamp</th>
                <th className="px-3 py-2">Actor</th>
                <th className="px-3 py-2">Role</th>
                <th className="px-3 py-2">Action</th>
                <th className="px-3 py-2">Resource</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-kk-border">
              {(data?.items || []).map((log: any) => (
                <tr key={log.id}>
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-[10px] text-kk-muted">
                    {log.created_at?.slice(0, 19).replace('T', ' ')}
                  </td>
                  <td className="px-3 py-2 font-mono text-[11px] text-kk-accent">{log.actor_username}</td>
                  <td className="px-3 py-2">{log.actor_role}</td>
                  <td className="px-3 py-2 font-mono text-[11px]">{log.action}</td>
                  <td className="px-3 py-2 font-mono text-[10px] text-kk-muted">
                    {log.resource_type}/{log.resource_id}
                  </td>
                  <td className="px-3 py-2"><StatusBadge status={log.status} /></td>
                  <td className="max-w-[260px] truncate px-3 py-2 font-mono text-[10px] text-kk-muted">
                    {JSON.stringify(log.details)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
