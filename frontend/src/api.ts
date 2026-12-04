export type DeviceStatus = 'online' | 'offline'
export type DeviceType = 'router' | 'switch' | 'server'
export type UserRole = 'admin' | 'viewer'

export type AuthUser = {
  username: string
  role: UserRole
  is_active: boolean
  created_at: string
}

export type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type DeviceSummary = {
  total_devices: number
  online_count: number
  offline_count: number
  device_types: DeviceType[]
}

export type DeviceTypeAnalytics = {
  device_type: DeviceType
  online_count: number
  offline_count: number
  total_count: number
}

export type DeviceAlertAnalytics = {
  device_id: string
  device_name: string
  alert_count: number
}

export type LatestAlertAnalytics = {
  alert_id: number
  device_id: string
  device_name: string
  message: string
  timestamp: string
}

export type DeviceAnalytics = {
  total_devices: number
  online_count: number
  offline_count: number
  devices_by_type: DeviceTypeAnalytics[]
  total_alerts: number
  alert_counts_per_device: DeviceAlertAnalytics[]
  repeated_alert_devices: DeviceAlertAnalytics[]
  latest_alerts: LatestAlertAnalytics[]
}

export type DeviceCreate = Omit<Device, 'status'> & { status?: DeviceStatus }

export type DeviceFilters = {
  search: string
  status: DeviceStatus | ''
  deviceType: DeviceType | ''
}

let accessToken: string | null = null
let unauthorizedHandler: (() => void) | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}

async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const body = (await response.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) {
        message = body.detail
          .map((item) => (typeof item === 'object' && item !== null && 'msg' in item ? String(item.msg) : 'Invalid input'))
          .join('. ')
      }
    } catch {
      // Keep the status-based message if the response body isn't JSON.
    }
    throw new Error(message)
  }
  return (await response.json()) as T
}

async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
  const response = await fetch(`/api${path}`, { ...init, headers })
  if (response.status === 401 && accessToken) unauthorizedHandler?.()
  return readJson<T>(response)
}

export async function login(username: string, password: string): Promise<string> {
  const result = await apiRequest<{ access_token: string; token_type: 'bearer'; expires_in: number }>(
    '/auth/login',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    },
  )
  return result.access_token
}

export function getProfile(): Promise<AuthUser> {
  return apiRequest<AuthUser>('/auth/me')
}

export async function fetchDevices(filters: DeviceFilters, signal?: AbortSignal): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search.trim()) params.set('search', filters.search.trim())
  if (filters.status) params.set('status', filters.status)
  if (filters.deviceType) params.set('device_type', filters.deviceType)
  const query = params.toString()
  return apiRequest<Device[]>(`/devices${query ? `?${query}` : ''}`, { signal })
}

export function fetchDeviceSummary(signal?: AbortSignal): Promise<DeviceSummary> {
  return apiRequest<DeviceSummary>('/devices/summary', { signal })
}

export function fetchDeviceAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  return apiRequest<DeviceAnalytics>('/analytics/devices', { signal })
}

export function fetchAlerts(signal?: AbortSignal) {
  return apiRequest<Array<{ device_id: string; message: string; timestamp: string }>>('/alerts', { signal })
}

export function registerDevice(device: DeviceCreate): Promise<Device> {
  return apiRequest<Device>('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
}

export function updateDeviceStatus(deviceId: string, status: DeviceStatus): Promise<Device> {
  return apiRequest<Device>(`/devices/${encodeURIComponent(deviceId)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
}
