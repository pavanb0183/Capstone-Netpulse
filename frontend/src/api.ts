export type DeviceStatus = 'online' | 'offline'
export type DeviceType = 'router' | 'switch' | 'server'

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

export async function fetchDevices(filters: DeviceFilters, signal?: AbortSignal): Promise<Device[]> {
  const params = new URLSearchParams()
  if (filters.search.trim()) params.set('search', filters.search.trim())
  if (filters.status) params.set('status', filters.status)
  if (filters.deviceType) params.set('device_type', filters.deviceType)
  const query = params.toString()
  const response = await fetch(`/api/devices${query ? `?${query}` : ''}`, { signal })
  return readJson<Device[]>(response)
}

export async function fetchDeviceSummary(signal?: AbortSignal): Promise<DeviceSummary> {
  const response = await fetch('/api/devices/summary', { signal })
  return readJson<DeviceSummary>(response)
}

export async function fetchDeviceAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  const response = await fetch('/api/analytics/devices', { signal })
  return readJson<DeviceAnalytics>(response)
}

export async function registerDevice(device: DeviceCreate): Promise<Device> {
  const response = await fetch('/api/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  return readJson<Device>(response)
}
