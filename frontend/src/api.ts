export type DeviceType = 'router' | 'switch' | 'server'
export type DeviceStatus = 'online' | 'offline'

export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
  location: string
}

export type NewDevice = Omit<Device, 'status'>

export type DeviceFilters = {
  search: string
  status: DeviceStatus | ''
  device_type: DeviceType | ''
}

export async function listDevices(signal: AbortSignal, filters?: DeviceFilters): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters?.search.trim()) params.set('search', filters.search.trim())
  if (filters?.status) params.set('status', filters.status)
  if (filters?.device_type) params.set('device_type', filters.device_type)
  const query = params.toString()
  const response = await fetch(query ? `/api/devices?${query}` : '/api/devices', { signal })
  if (response.status === 401) throw new Error('Please sign in to access the inventory.')
  if (!response.ok) throw new Error('Unable to load devices')
  const devices: Device[] = await response.json()
  if (!Array.isArray(devices)) throw new Error('Invalid device list')
  return devices
}

export async function registerDevice(device: NewDevice): Promise<Device> {
  const response = await fetch('/api/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || 'Could not register the device.')
  return response.json() as Promise<Device>
}

export async function editDevice(originalId: string, device: NewDevice): Promise<Device> {
  const response = await fetch(`/api/devices/${encodeURIComponent(originalId)}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || 'Could not update the device.')
  return response.json() as Promise<Device>
}

export type Access = { can_edit: boolean; is_admin: boolean; request_status: 'pending' | 'approved' | 'denied' | null }

export async function getAccess(signal?: AbortSignal): Promise<Access> {
  const response = await fetch('/api/access', { signal })
  if (!response.ok) throw new Error('Could not load access permissions.')
  return response.json() as Promise<Access>
}

export async function requestAccess(): Promise<Access> {
  const response = await fetch('/api/access', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } })
  if (!response.ok) throw new Error('Could not request editing access.')
  return response.json() as Promise<Access>
}

export function csrfToken(): string {
  return decodeURIComponent(document.cookie.split('; ').find((cookie) => cookie.startsWith('csrftoken='))?.split('=')[1] ?? '')
}

export type Alert = { device_id: string; message: string; timestamp: string }

export async function listAlerts(signal: AbortSignal): Promise<Alert[]> {
  const response = await fetch('/api/alerts', { signal })
  if (!response.ok) throw new Error('Could not load alerts')
  return response.json() as Promise<Alert[]>
}

export async function updateStatus(deviceId: string, status: DeviceStatus): Promise<void> {
  const response = await fetch(`/api/devices/${encodeURIComponent(deviceId)}/status`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ status }),
  })
  if (!response.ok) throw new Error(response.status === 403 ? 'Editing access is required to change status.' : 'Could not change status.')
}

export async function probeDevice(deviceId: string): Promise<void> {
  const response = await fetch(`/api/devices/${encodeURIComponent(deviceId)}/probe`)
  if (!response.ok) throw new Error('Could not run simulated probe.')
}