import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Lock, ShieldCheck } from 'lucide-react'
import { apiFetch } from '../api'
import { useAppStore } from '../store'
import { BrandLogo } from '../components/Shared'

const DEMO_ACCOUNTS = [
  { role: 'Administrator', user: 'admin', pass: 'Admin@2026!' },
  { role: 'Supervisor', user: 'supervisor', pass: 'Super@2026!' },
  { role: 'Analyst', user: 'analyst', pass: 'Analyst@2026!' },
  { role: 'Read-only', user: 'viewer', pass: 'Viewer@2026!' },
]

export const LoginPage: React.FC = () => {
  const [username, setUsername] = useState('supervisor')
  const [password, setPassword] = useState('Super@2026!')
  const [totpCode, setTotpCode] = useState('')
  const [needsMfa, setNeedsMfa] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const setAuth = useAppStore((s) => s.setAuth)
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await apiFetch('/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          username,
          password,
          totp_code: totpCode || undefined,
        }),
      })
      setAuth(res.access_token, res.user)
      navigate('/')
    } catch (err: any) {
      if (String(err.message).toLowerCase().includes('mfa')) {
        setNeedsMfa(true)
      }
      setError(err.message || 'Authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#08111F] p-4 text-[#F1F5F9]">
      <div className="w-full max-w-md rounded-lg border border-[#1E324F] bg-[#111E32] p-7">
        <div className="mb-6 flex items-center gap-3">
          <BrandLogo size={38} />
          <div>
            <h1 className="text-lg font-bold tracking-wider">KALAM KAVALAN</h1>
            <p className="font-mono text-[10px] uppercase tracking-widest text-[#14B8A6]">
              Event-Aware Cyber Patrol & Digital Intelligence
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#94A3B8]">Username or Email</label>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="kk-input bg-[#0B1628]"
              required
              autoFocus
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[#94A3B8]">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="kk-input bg-[#0B1628]"
              required
            />
          </div>
          {needsMfa && (
            <div>
              <label className="mb-1 block text-xs font-medium text-[#94A3B8]">MFA Verification Code (6 digits)</label>
              <input
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                className="kk-input bg-[#0B1628] font-mono"
                placeholder="123456"
              />
            </div>
          )}

          {error && (
            <div className="rounded border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
              {error}
            </div>
          )}

          <button type="submit" disabled={loading} className="kk-btn-primary w-full py-2.5 text-xs">
            <Lock size={13} />
            {loading ? 'Authenticating...' : 'Sign In to Operations Console'}
          </button>
        </form>

        <div className="mt-6 border-t border-[#1E324F] pt-4">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-medium text-[#94A3B8]">
            <ShieldCheck size={13} className="text-[#14B8A6]" />
            <span>Authorized RBAC Role Profiles (Local Demo Credentials)</span>
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.user}
                type="button"
                onClick={() => {
                  setUsername(acc.user)
                  setPassword(acc.pass)
                }}
                className="rounded border border-[#1E324F] bg-[#0B1628] px-2.5 py-1.5 text-left transition hover:border-[#2684FF]"
              >
                <div className="text-[11px] font-semibold text-[#F1F5F9]">{acc.role}</div>
                <div className="font-mono text-[10px] text-[#94A3B8]">{acc.user}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
