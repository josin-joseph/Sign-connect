export type Profile = {
  id: string
  email: string
  full_name: string
  avatar: string | null
  preferred_language: 'ml' | 'en'
  isl_enabled: boolean
  voice_output: boolean
  date_joined: string
}

export type MeetingInfo = {
  id: string
  code: string
  room_code: string
  title: string
  status: 'scheduled' | 'live' | 'ended'
  host_name: string
  join_url: string
  expires_at: string
}

export type MeetingToken = {
  server_url: string
  token: string
  room_name: string
  role: 'host' | 'participant'
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')
const ACCESS_KEY = 'isl_access'
const REFRESH_KEY = 'isl_refresh'
let refreshInFlight: Promise<boolean> | null = null

export function hasSession() { return Boolean(sessionStorage.getItem(ACCESS_KEY)) }
export function clearSession() {
  sessionStorage.removeItem(ACCESS_KEY)
  sessionStorage.removeItem(REFRESH_KEY)
}

async function refreshSession(): Promise<boolean> {
  const refresh = sessionStorage.getItem(REFRESH_KEY)
  if (!refresh) return false
  try {
    const response = await fetch(`${API_BASE}/auth/refresh/`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh }),
    })
    if (!response.ok) { clearSession(); return false }
    const body = await response.json()
    sessionStorage.setItem(ACCESS_KEY, body.access)
    if (body.refresh) sessionStorage.setItem(REFRESH_KEY, body.refresh)
    return true
  } catch { clearSession(); return false }
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Content-Type', 'application/json')
  const access = sessionStorage.getItem(ACCESS_KEY)
  if (access) headers.set('Authorization', `Bearer ${access}`)
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  const doesNotRefresh = ['/auth/login/', '/auth/register/', '/auth/refresh/', '/auth/logout/'].includes(path)
  if (response.status === 401 && retry && !doesNotRefresh) {
    refreshInFlight ??= refreshSession().finally(() => { refreshInFlight = null })
    if (await refreshInFlight) return request<T>(path, init, false)
    clearSession()
    throw new Error('Your session expired. Please sign in again.')
  }
  const body = response.status === 204 ? null : await response.json().catch(() => ({}))
  if (!response.ok) {
    const first = Object.values(body as Record<string, unknown>).flatMap(value => Array.isArray(value) ? value : [value])[0]
    throw new Error(typeof first === 'string' ? first : `Request failed (${response.status}).`)
  }
  return body as T
}

export const api = {
  register: (data: { email: string; full_name: string; password: string; password_confirm: string }) =>
    request<Profile>('/auth/register/', { method: 'POST', body: JSON.stringify(data) }, false),
  async login(email: string, password: string) {
    const tokens = await request<{ access: string; refresh: string }>('/auth/login/', { method: 'POST', body: JSON.stringify({ email, password }) }, false)
    sessionStorage.setItem(ACCESS_KEY, tokens.access)
    sessionStorage.setItem(REFRESH_KEY, tokens.refresh)
    return this.me()
  },
  me: () => request<Profile>('/auth/me/'),
  updateProfile: (data: Pick<Profile, 'full_name' | 'preferred_language' | 'isl_enabled' | 'voice_output'>) =>
    request<Profile>('/auth/me/', { method: 'PATCH', body: JSON.stringify(data) }),
  async logout() {
    const refresh = sessionStorage.getItem(REFRESH_KEY)
    try {
      if (refresh) await request('/auth/logout/', { method: 'POST', body: JSON.stringify({ refresh }) }, false)
    } finally { clearSession() }
  },
  createMeeting: (title = 'Sign Connect meeting') => request<MeetingInfo>('/meetings/', { method: 'POST', body: JSON.stringify({ title }) }),
  meeting: (code: string) => request<MeetingInfo>(`/meetings/${encodeURIComponent(code)}/`),
  joinMeeting: (code: string, displayName: string) => request<{ accepted: boolean; role: MeetingToken['role']; meeting: MeetingInfo }>(`/meetings/${encodeURIComponent(code)}/join/`, { method: 'POST', body: JSON.stringify({ display_name: displayName }) }),
  meetingToken: (code: string) => request<MeetingToken>(`/meetings/${encodeURIComponent(code)}/token/`, { method: 'POST', body: '{}' }),
  leaveMeeting: (code: string) => request<void>(`/meetings/${encodeURIComponent(code)}/leave/`, { method: 'POST', body: '{}' }),
  endMeeting: (code: string) => request<{ status: MeetingInfo['status'] }>(`/meetings/${encodeURIComponent(code)}/end/`, { method: 'POST', body: '{}' }),
  meetingHistory: () => request<MeetingInfo[]>('/meetings/history/'),
}

export function accessToken() { return sessionStorage.getItem(ACCESS_KEY) }
