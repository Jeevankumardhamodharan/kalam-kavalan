import React, { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Shield } from 'lucide-react'
import { apiFetch } from '../api'
import { useAppStore } from '../store'
import { ErrorPanel, LoadingSkeleton, StatusBadge } from '../components/Shared'

export const SystemSettings: React.FC = () => {
  const qc = useQueryClient()
  const { user, addNotification } = useAppStore()
  const [mfaSecret, setMfaSecret] = useState('')

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['settings'],
    queryFn: () => apiFetch('/settings'),
  })

  const thresholdMut = useMutation({
    mutationFn: (val: any) => apiFetch('/settings/risk_thresholds', { method: 'PUT', body: JSON.stringify({ value: val }) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['settings'] })
      addNotification({ title: 'Settings Saved', detail: 'Risk thresholds updated.', severity: 'success' })
    },
    onError: (e: any) => addNotification({ title: 'Restricted', detail: e.message, severity: 'warning' }),
  })

  const toggleMfa = async () => {
    if (user?.mfa_enabled) {
      await apiFetch('/auth/mfa/disable', { method: 'POST' })
      setMfaSecret('')
      addNotification({ title: 'MFA Disabled', detail: 'Account MFA removed.', severity: 'info' })
    } else {
      const res = await apiFetch('/auth/mfa/setup', { method: 'POST' })
      setMfaSecret(res.secret)
      addNotification({ title: 'MFA Enabled', detail: 'Store TOTP secret securely.', severity: 'success' })
    }
    qc.invalidateQueries({ queryKey: ['settings'] })
  }

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const thresholds = data?.settings?.risk_thresholds?.value || { moderate: 25, high: 50, critical: 75 }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold">System Settings & Security Configuration</h1>
        <p className="text-xs text-kk-muted">
          Configure prototype risk thresholds, inspect AI/NLP/OCR runtime readiness, manage MFA, and review RBAC accounts.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="kk-card space-y-3 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wide">AI, NLP & OCR Runtime Status</h2>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between rounded border border-kk-border bg-kk-panelAlt p-2.5">
              <span>AI Provider</span>
              <span className="font-mono text-kk-teal">{data?.ai_provider_status?.active_provider}</span>
            </div>
            <div className="flex justify-between rounded border border-kk-border bg-kk-panelAlt p-2.5">
              <span>Multilingual NLP Engine</span>
              <span className="font-mono text-kk-accent">{data?.nlp_status?.mode}</span>
            </div>
            <div className="flex justify-between rounded border border-kk-border bg-kk-panelAlt p-2.5">
              <span>OCR Engine (Tamil + English)</span>
              <StatusBadge status={data?.ocr_status?.engine} />
            </div>
            <p className="text-[11px] text-kk-muted">{data?.ocr_status?.note}</p>
          </div>
        </div>

        <div className="kk-card space-y-3 p-4">
          <h2 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide">
            <Shield size={14} className="text-kk-teal" /> Account Multi-Factor Authentication (TOTP)
          </h2>
          <p className="text-xs text-kk-muted">
            Current account: <span className="font-mono text-kk-text">{user?.username}</span> ({user?.role})
          </p>
          <button onClick={toggleMfa} className="kk-btn-secondary">
            {user?.mfa_enabled ? 'Disable MFA' : 'Enable TOTP MFA'}
          </button>
          {mfaSecret && (
            <div className="rounded border border-kk-teal/40 bg-kk-teal/10 p-2.5 font-mono text-[11px] text-kk-teal">
              TOTP Secret (save in authenticator app): {mfaSecret}
            </div>
          )}
        </div>

        <div className="kk-card space-y-3 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wide">Prototype Risk Band Thresholds</h2>
          <div className="grid grid-cols-3 gap-2 font-mono text-xs">
            <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
              <div className="text-[10px] text-kk-muted">Moderate ≥</div>
              <div className="text-lg font-bold text-amber-400">{thresholds.moderate}</div>
            </div>
            <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
              <div className="text-[10px] text-kk-muted">High ≥</div>
              <div className="text-lg font-bold text-orange-400">{thresholds.high}</div>
            </div>
            <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
              <div className="text-[10px] text-kk-muted">Critical ≥</div>
              <div className="text-lg font-bold text-red-400">{thresholds.critical}</div>
            </div>
          </div>
          <div className="flex gap-2">
            <button onClick={() => thresholdMut.mutate({ moderate: 25, high: 50, critical: 75, prototype_label: true })} className="kk-btn-secondary">
              Default (25/50/75)
            </button>
            <button onClick={() => thresholdMut.mutate({ moderate: 30, high: 60, critical: 80, prototype_label: true })} className="kk-btn-secondary">
              Strict (30/60/80)
            </button>
          </div>
        </div>

        <div className="kk-card space-y-2 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wide">Authorized RBAC Accounts</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-kk-border text-[10px] uppercase text-kk-muted">
                <tr>
                  <th className="py-1.5">Username</th>
                  <th className="py-1.5">Role</th>
                  <th className="py-1.5">Badge</th>
                  <th className="py-1.5">MFA</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-kk-border font-mono text-[11px]">
                {(data?.users || []).map((u: any) => (
                  <tr key={u.username}>
                    <td className="py-1.5 text-kk-accent">{u.username}</td>
                    <td className="py-1.5 font-sans">{u.role}</td>
                    <td className="py-1.5 text-kk-muted">{u.badge_code}</td>
                    <td className="py-1.5">{u.mfa_enabled ? 'ON' : 'OFF'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
