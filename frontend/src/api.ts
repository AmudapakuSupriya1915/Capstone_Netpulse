export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'
export type Role = 'admin' | 'viewer' | 'editor'

const fastApiMode = import.meta.env.MODE === 'fastapi'

export type AuthUser = {
  username: string
  role: Role
  is_active: boolean
  created_at: string
  can_edit: boolean
  is_admin: boolean
  request_status: 'pending' | 'approved' | 'denied' | null
}

export type Access = { can_edit: boolean; is_admin: boolean; request_status: AuthUser['request_status'] }

export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
  location: string
}

export type NewDevice = Pick<Device, 'device_id' | 'name' | 'device_type' | 'ip_address' | 'location'>

export type DeviceFilters = {
  search: string
  status: DeviceStatus | ''
  device_type: DeviceType | ''
}

export type Alert = { device_id: string; message: string; timestamp: string }
export type Probe = { device_id: string; reachable: boolean; simulated: boolean }
type TokenResponse = { access_token: string; token_type: 'bearer'; expires_in: number }

let accessToken: string | null = null
let unauthorizedHandler: (() => void) | null = null
const pendingRequests = new Set<AbortController>()

export function setAccessToken(token: string | null): void {
  if (!token) cancelPendingRequests()
  accessToken = token
}

export function cancelPendingRequests(): void {
  for (const controller of pendingRequests) controller.abort()
  pendingRequests.clear()
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

async function request(path: string, init: RequestInit = {}, authenticated = true): Promise<Response> {
  const headers = new Headers(init.headers)
  if (fastApiMode && accessToken && authenticated) headers.set('Authorization', `Bearer ${accessToken}`)
  const { signal: externalSignal, ...requestInit } = init
  const controller = new AbortController()
  const relayAbort = () => controller.abort()
  if (externalSignal?.aborted) controller.abort()
  else externalSignal?.addEventListener('abort', relayAbort, { once: true })
  if (authenticated) pendingRequests.add(controller)
  try {
    const response = await fetch(path, {
      ...requestInit,
      headers,
      signal: controller.signal,
      credentials: fastApiMode ? 'omit' : 'same-origin',
    })
    if (response.status === 401 && authenticated) {
      pendingRequests.delete(controller)
      setAccessToken(null)
      unauthorizedHandler?.()
    }
    return response
  } finally {
    pendingRequests.delete(controller)
    externalSignal?.removeEventListener('abort', relayAbort)
  }
}

async function errorMessage(response: Response, fallback: string): Promise<string> {
  const payload: unknown = await response.json().catch(() => null)
  if (payload && typeof payload === 'object' && 'detail' in payload && typeof payload.detail === 'string') {
    return payload.detail
  }
  return fallback
}

export async function login(username: string, password: string): Promise<TokenResponse> {
  const response = await request('/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  }, false)
  if (!response.ok) throw new Error('Unable to sign in with those credentials.')
  return response.json() as Promise<TokenResponse>
}

export async function register(username: string, password: string): Promise<void> {
  const response = await request('/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  }, false)
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Unable to create your account.'))
  }
}

export async function getCurrentUser(): Promise<AuthUser> {
  if (!fastApiMode) {
    const access = await getAccess()
    return {
      username: 'Signed-in user',
      role: access.is_admin ? 'admin' : access.can_edit ? 'editor' : 'viewer',
      is_active: true,
      created_at: '',
      ...access,
    }
  }
  const response = await request('/auth/me')
  if (!response.ok) throw new Error('Your session has expired. Sign in again.')
  const profile = await response.json() as Omit<AuthUser, 'can_edit' | 'is_admin' | 'request_status'>
  return { ...profile, can_edit: profile.role === 'admin', is_admin: profile.role === 'admin', request_status: null }
}

export async function listDevices(signal: AbortSignal, filters?: DeviceFilters): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters?.search.trim()) params.set('search', filters.search.trim())
  if (filters?.status) params.set('status', filters.status)
  if (filters?.device_type) params.set('device_type', filters.device_type)
  const query = params.toString()
  const path = fastApiMode ? '/devices' : '/api/devices'
  const response = await request(query ? `${path}?${query}` : path, { signal })
  if (!response.ok) throw new Error(await errorMessage(response, 'Unable to load devices.'))
  const devices: Device[] = await response.json()
  if (!Array.isArray(devices)) throw new Error('Invalid device list.')
  return devices
}

export async function registerDevice(device: NewDevice): Promise<Device> {
  const response = await request(fastApiMode ? '/devices' : '/api/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw new Error(await errorMessage(response, 'Could not register the device.'))
  return response.json() as Promise<Device>
}

export async function editDevice(originalId: string, device: NewDevice): Promise<Device> {
  const endpoint = fastApiMode ? '/devices' : '/api/devices'
  const response = await request(`${endpoint}/${encodeURIComponent(originalId)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw new Error(await errorMessage(response, 'Could not update the device.'))
  return response.json() as Promise<Device>
}

export async function listAlerts(signal: AbortSignal): Promise<Alert[]> {
  const response = await request(fastApiMode ? '/alerts' : '/api/alerts', { signal })
  if (!response.ok) throw new Error(await errorMessage(response, 'Could not load alerts.'))
  return response.json() as Promise<Alert[]>
}

export async function updateStatus(deviceId: string, status: DeviceStatus): Promise<void> {
  const endpoint = fastApiMode ? '/devices' : '/api/devices'
  const response = await request(`${endpoint}/${encodeURIComponent(deviceId)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!response.ok) {
    throw new Error(response.status === 403 ? 'Administrator access is required to change status.' : await errorMessage(response, 'Could not change status.'))
  }
}

export async function probeDevice(deviceId: string): Promise<Probe> {
  const endpoint = fastApiMode ? '/devices' : '/api/devices'
  const response = await request(`${endpoint}/${encodeURIComponent(deviceId)}/probe`)
  if (!response.ok) throw new Error(await errorMessage(response, 'Could not run simulated probe.'))
  return response.json() as Promise<Probe>
}

export async function getAccess(signal?: AbortSignal): Promise<Access> {
  const response = await request('/api/access', { signal })
  if (!response.ok) throw new Error('Could not load access permissions.')
  return response.json() as Promise<Access>
}

export async function requestAccess(): Promise<Access> {
  const response = await request('/api/access', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } })
  if (!response.ok) throw new Error('Could not request editing access.')
  return response.json() as Promise<Access>
}

export async function djangoLogout(): Promise<void> {
  await request('/accounts/logout/', {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
  }, false)
}

function csrfToken(): string {
  return decodeURIComponent(document.cookie.split('; ').find((cookie) => cookie.startsWith('csrftoken='))?.split('=')[1] ?? '')
}