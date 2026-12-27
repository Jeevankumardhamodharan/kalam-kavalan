import { create } from 'zustand'

export interface AuthUser {
  id: number
  username: string
  email: string
  full_name: string
  badge_code: string
  role: string
  permissions: string[]
  mfa_enabled: boolean
}

export interface LiveNotification {
  id: string
  title: string
  detail: string
  severity: 'info' | 'warning' | 'critical' | 'success'
  timestamp: string
}

interface AppState {
  token: string | null
  user: AuthUser | null
  theme: 'dark' | 'light'
  sidebarCollapsed: boolean
  globalSearch: string
  patrolStatus: string
  wsConnected: boolean
  notifications: LiveNotification[]
  lastDemoResult: any | null
  setAuth: (token: string, user: AuthUser) => void
  clearAuth: () => void
  toggleTheme: () => void
  toggleSidebar: () => void
  setGlobalSearch: (v: string) => void
  setPatrolStatus: (s: string) => void
  setWsConnected: (c: boolean) => void
  addNotification: (n: Omit<LiveNotification, 'id' | 'timestamp'>) => void
  clearNotifications: () => void
  setLastDemoResult: (r: any | null) => void
}

const storedToken = localStorage.getItem('kk_token')
const storedUser = localStorage.getItem('kk_user')
const storedTheme = (localStorage.getItem('kk_theme') as 'dark' | 'light') || 'dark'

if (storedTheme === 'dark') {
  document.documentElement.classList.add('dark')
} else {
  document.documentElement.classList.remove('dark')
}

export const useAppStore = create<AppState>((set) => ({
  token: storedToken,
  user: storedUser ? JSON.parse(storedUser) : null,
  theme: storedTheme,
  sidebarCollapsed: false,
  globalSearch: '',
  patrolStatus: 'Running',
  wsConnected: false,
  notifications: [],
  lastDemoResult: null,
  setAuth: (token, user) => {
    localStorage.setItem('kk_token', token)
    localStorage.setItem('kk_user', JSON.stringify(user))
    set({ token, user })
  },
  clearAuth: () => {
    localStorage.removeItem('kk_token')
    localStorage.removeItem('kk_user')
    set({ token: null, user: null })
  },
  toggleTheme: () =>
    set((s) => {
      const next = s.theme === 'dark' ? 'light' : 'dark'
      localStorage.setItem('kk_theme', next)
      if (next === 'dark') document.documentElement.classList.add('dark')
      else document.documentElement.classList.remove('dark')
      return { theme: next }
    }),
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setGlobalSearch: (v) => set({ globalSearch: v }),
  setPatrolStatus: (s) => set({ patrolStatus: s }),
  setWsConnected: (c) => set({ wsConnected: c }),
  addNotification: (n) =>
    set((s) => ({
      notifications: [
        { ...n, id: `${Date.now()}-${Math.random()}`, timestamp: new Date().toISOString() },
        ...s.notifications,
      ].slice(0, 25),
    })),
  clearNotifications: () => set({ notifications: [] }),
  setLastDemoResult: (r) => set({ lastDemoResult: r }),
}))
