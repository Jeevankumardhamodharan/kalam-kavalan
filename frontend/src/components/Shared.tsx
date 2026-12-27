import React from 'react'

/** Original minimal geometric logo representing a digital shield, time arc, and intelligence node. */
export const BrandLogo: React.FC<{ size?: number }> = ({ size = 28 }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 36 36"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-label="KALAM KAVALAN Logo"
    className="shrink-0"
  >
    <path
      d="M18 3L5 8.2V17.4C5 25.1 10.6 30.9 18 33C25.4 30.9 31 25.1 31 17.4V8.2L18 3Z"
      fill="#0B1628"
      stroke="#2684FF"
      strokeWidth="2"
      strokeLinejoin="round"
    />
    <path
      d="M18 9.5C13.86 9.5 10.5 12.86 10.5 17C10.5 21.14 13.86 24.5 18 24.5C21.38 24.5 24.24 22.26 25.18 19.18"
      stroke="#14B8A6"
      strokeWidth="1.9"
      strokeLinecap="round"
    />
    <path
      d="M18 12.8V17L21.5 19"
      stroke="#F1F5F9"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <circle cx="24.5" cy="12" r="2.2" fill="#2684FF" />
  </svg>
)

export const RiskBadge: React.FC<{ level: string; score?: number }> = ({ level, score }) => {
  const norm = (level || 'Low').toLowerCase()
  let cls = 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
  if (norm === 'critical') cls = 'bg-red-500/15 text-red-400 border-red-500/30'
  else if (norm === 'high') cls = 'bg-orange-500/15 text-orange-400 border-orange-500/30'
  else if (norm === 'moderate' || norm === 'medium') cls = 'bg-amber-500/15 text-amber-400 border-amber-500/30'
  return (
    <span className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wide ${cls}`}>
      {level}
      {typeof score === 'number' ? ` ${score.toFixed(0)}` : ''}
    </span>
  )
}

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = (status || '').toLowerCase()
  let cls = 'bg-slate-500/15 text-slate-300 border-slate-500/30'
  if (s.includes('verified') || s.includes('approved') || s.includes('completed') || s.includes('online') || s.includes('resolved') || s.includes('confirmed')) {
    cls = 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
  } else if (s.includes('discrepancy') || s.includes('critical') || s.includes('denied') || s.includes('rejected') || s.includes('offline')) {
    cls = 'bg-red-500/15 text-red-400 border-red-500/30'
  } else if (s.includes('pending') || s.includes('unverified') || s.includes('degraded') || s.includes('review') || s.includes('paused')) {
    cls = 'bg-amber-500/15 text-amber-400 border-amber-500/30'
  } else if (s.includes('running') || s.includes('active') || s.includes('scheduled')) {
    cls = 'bg-blue-500/15 text-blue-400 border-blue-500/30'
  }
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-[10px] font-medium ${cls}`}>
      {status}
    </span>
  )
}

export const LoadingSkeleton: React.FC<{ rows?: number }> = ({ rows = 5 }) => (
  <div className="space-y-3 p-4">
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="h-9 animate-pulse rounded-md bg-kk-border/40" />
    ))}
  </div>
)

export const ErrorPanel: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="kk-card flex items-center justify-between gap-4 border-red-500/40 bg-red-500/10 p-4 text-xs text-red-300">
    <span>{message}</span>
    {onRetry && (
      <button onClick={onRetry} className="kk-btn-secondary border-red-500/40 text-red-200">
        Retry
      </button>
    )}
  </div>
)

export const EmptyState: React.FC<{ title: string; subtitle: string }> = ({ title, subtitle }) => (
  <div className="kk-card flex flex-col items-center justify-center p-10 text-center">
    <p className="text-sm font-semibold text-kk-text">{title}</p>
    <p className="mt-1 max-w-md text-xs text-kk-muted">{subtitle}</p>
  </div>
)
