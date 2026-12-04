import { useEffect, useState, type FormEvent } from 'react'
import { fetchDeviceAnalytics, fetchDeviceSummary, fetchDevices, registerDevice, updateDeviceStatus, type AuthUser, type Device, type DeviceAnalytics, type DeviceCreate, type DeviceFilters, type DeviceStatus, type DeviceSummary, type DeviceType } from './api'
import { useAuth } from './AuthContext'
import { LoginPage } from './LoginPage'
import './App.css'

const emptyFilters: DeviceFilters = { search: '', status: '', deviceType: '' }

function formatTimestamp(value: string) {
  const timestamp = new Date(value)
  return Number.isNaN(timestamp.getTime()) ? value : timestamp.toLocaleString()
}

function Dashboard({ user, onLogout }: { user: AuthUser; onLogout: () => void }) {
  const [devices, setDevices] = useState<Device[]>([])
  const [summary, setSummary] = useState<DeviceSummary | null>(null)
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [filters, setFilters] = useState<DeviceFilters>(emptyFilters)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [analyticsLoading, setAnalyticsLoading] = useState(true)
  const [analyticsError, setAnalyticsError] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [formOpen, setFormOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [statusDrafts, setStatusDrafts] = useState<Record<string, DeviceStatus>>({})
  const [statusSaving, setStatusSaving] = useState<string | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    async function loadInventory() {
      setLoading(true)
      setError(null)
      try {
        setDevices(await fetchDevices(filters, controller.signal))
      } catch (requestError) {
        if (requestError instanceof DOMException && requestError.name === 'AbortError') return
        setError(requestError instanceof Error ? requestError.message : 'Unable to load devices')
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }

    void loadInventory()
    return () => controller.abort()
  }, [filters, refreshKey])

  useEffect(() => {
    const controller = new AbortController()

    async function loadAnalytics() {
      setAnalyticsLoading(true)
      setAnalyticsError(null)
      try {
        const [fullSummary, deviceAnalytics] = await Promise.all([
          fetchDeviceSummary(controller.signal),
          fetchDeviceAnalytics(controller.signal),
        ])
        setSummary(fullSummary)
        setAnalytics(deviceAnalytics)
      } catch (requestError) {
        if (requestError instanceof DOMException && requestError.name === 'AbortError') return
        setAnalyticsError(requestError instanceof Error ? requestError.message : 'Unable to load analytics')
      } finally {
        if (!controller.signal.aborted) setAnalyticsLoading(false)
      }
    }

    void loadAnalytics()
    return () => controller.abort()
  }, [refreshKey])

  async function handleRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setFormError(null)
    setSuccessMessage(null)
    const formData = new FormData(event.currentTarget)
    const device: DeviceCreate = {
      device_id: String(formData.get('device_id')).trim(),
      name: String(formData.get('name')).trim(),
      device_type: String(formData.get('device_type')) as DeviceType,
      ip_address: String(formData.get('ip_address')).trim(),
      status: String(formData.get('status')) as DeviceStatus,
    }

    try {
      const created = await registerDevice(device)
      setSuccessMessage(`${created.name} was registered successfully.`)
      setFormOpen(false)
      setFilters(emptyFilters)
      setRefreshKey((key) => key + 1)
    } catch (requestError) {
      setFormError(requestError instanceof Error ? requestError.message : 'Unable to register device')
    } finally {
      setSubmitting(false)
    }
  }

  async function saveDeviceStatus(device: Device) {
    const nextStatus = statusDrafts[device.device_id] ?? device.status
    if (nextStatus === device.status) return
    setStatusSaving(device.device_id)
    setStatusError(null)
    try {
      await updateDeviceStatus(device.device_id, nextStatus)
      setSuccessMessage(`${device.name} status updated.`)
      setStatusDrafts((drafts) => {
        const next = { ...drafts }
        delete next[device.device_id]
        return next
      })
      setRefreshKey((key) => key + 1)
    } catch (requestError) {
      setStatusError(requestError instanceof Error ? requestError.message : 'Unable to update device status')
    } finally {
      setStatusSaving(null)
    }
  }

  function updateFilter<K extends keyof DeviceFilters>(key: K, value: DeviceFilters[K]) {
    setFilters((current) => ({ ...current, [key]: value }))
  }

  const hasActiveFilters = Boolean(filters.search || filters.status || filters.deviceType)

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="NetPulse dashboard">
          <span className="brand-mark" aria-hidden="true">N</span>
          <span>NetPulse</span>
        </a>
        <div className="topbar-meta">
          <span className="connection-dot" aria-hidden="true" />
          <span>Network operations</span>
          <span className="topbar-divider" />
          <span className="account-name">{user.username}</span>
          <span className="role-badge">{user.role}</span>
          <button type="button" className="logout-button" onClick={onLogout}>Log out</button>
        </div>
      </header>

      <main className="main-content">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">FLEET OVERVIEW</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">Live status across registered network infrastructure.</p>
          </div>
          <div className="heading-actions">
            <button
              className="refresh-button"
              type="button"
              onClick={() => setRefreshKey((key) => key + 1)}
              disabled={loading}
              aria-label="Refresh device inventory"
              title="Refresh inventory"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M20 7v5h-5M4 17v-5h5" />
                <path d="M5.6 9a7 7 0 0 1 11.6-2L20 12M4 12l2.8 5a7 7 0 0 0 11.6-2" />
              </svg>
            </button>
            {user.role === 'admin' && (
              <button className="add-device-button" type="button" onClick={() => { setFormError(null); setFormOpen(true) }}>
                <span aria-hidden="true">+</span>Add Device
              </button>
            )}
          </div>
        </section>

        {successMessage && <div className="success-banner" role="status">{successMessage}</div>}

        <section className="summary-grid" aria-label="Device summary">
          <article className="summary-item summary-total">
            <div className="summary-label"><span className="summary-icon inventory-icon" aria-hidden="true">▤</span>Total devices</div>
            <div className="summary-value">{summary?.total_devices ?? '—'}</div>
            <div className="summary-foot">Registered in NetPulse</div>
          </article>
          <article className="summary-item summary-online">
            <div className="summary-label"><span className="summary-icon online-icon" aria-hidden="true">●</span>Online</div>
            <div className="summary-value">{summary?.online_count ?? '—'}</div>
            <div className="summary-foot">Devices responding</div>
          </article>
          <article className="summary-item summary-offline">
            <div className="summary-label"><span className="summary-icon offline-icon" aria-hidden="true">◌</span>Offline</div>
            <div className="summary-value">{summary?.offline_count ?? '—'}</div>
            <div className="summary-foot">Devices needing attention</div>
          </article>
        </section>

        <section className="analytics-grid" aria-label="Device and alert analytics">
          <article className="analytics-panel" aria-labelledby="device-analytics-title">
            <div className="analytics-panel-heading">
              <div><p className="eyebrow">FLEET HEALTH</p><h2 id="device-analytics-title">Device analytics</h2></div>
              <div className="chart-legend" aria-label="Chart legend">
                <span><i className="legend-online" />Online</span>
                <span><i className="legend-offline" />Offline</span>
              </div>
            </div>
            {analyticsLoading && <div className="analytics-state" role="status">Loading device analytics…</div>}
            {!analyticsLoading && analyticsError && <div className="analytics-state analytics-error" role="alert">{analyticsError}</div>}
            {!analyticsLoading && !analyticsError && analytics && (
              <div className="type-analytics-list">
                {analytics.devices_by_type.map((group) => {
                  const onlineWidth = group.total_count ? `${(group.online_count / group.total_count) * 100}%` : '0%'
                  const offlineWidth = group.total_count ? `${(group.offline_count / group.total_count) * 100}%` : '0%'
                  return (
                    <div className="type-analytics-row" key={group.device_type}>
                      <div className="type-analytics-meta">
                        <span>{group.device_type}</span>
                        <strong>{group.total_count}</strong>
                      </div>
                      <div className="stacked-bar" role="img" aria-label={`${group.device_type}: ${group.online_count} online, ${group.offline_count} offline`}>
                        <span className="bar-online" style={{ width: onlineWidth }} />
                        <span className="bar-offline" style={{ width: offlineWidth }} />
                      </div>
                      <div className="type-analytics-counts"><span>{group.online_count} online</span><span>{group.offline_count} offline</span></div>
                    </div>
                  )
                })}
              </div>
            )}
          </article>

          <article className="analytics-panel alert-analytics-panel" aria-labelledby="alert-analytics-title">
            <div className="analytics-panel-heading">
              <div><p className="eyebrow">EVENT ACTIVITY</p><h2 id="alert-analytics-title">Alert analytics</h2></div>
            </div>
            {analyticsLoading && <div className="analytics-state" role="status">Loading alert analytics…</div>}
            {!analyticsLoading && analyticsError && <div className="analytics-state analytics-error" role="alert">{analyticsError}</div>}
            {!analyticsLoading && !analyticsError && analytics && (
              <>
                <div className="alert-stat-grid">
                  <div><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div>
                  <div><span>Repeated devices</span><strong>{analytics.repeated_alert_devices.length}</strong></div>
                </div>
                <div className="alert-subsection">
                  <h3>Repeated-alert devices</h3>
                  {analytics.repeated_alert_devices.length === 0 ? (
                    <p className="analytics-empty">No devices have repeated alerts.</p>
                  ) : (
                    <div className="repeat-device-list">
                      {analytics.repeated_alert_devices.map((device) => (
                        <div className="repeat-device-row" key={device.device_id}>
                          <span><strong>{device.device_name}</strong><small>{device.device_id}</small></span>
                          <span className="alert-count">{device.alert_count} alerts</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                <div className="alert-subsection latest-alerts-section">
                  <h3>Latest alerts</h3>
                  {analytics.latest_alerts.length === 0 ? (
                    <p className="analytics-empty">No alerts recorded.</p>
                  ) : (
                    <div className="latest-alert-list">
                      {analytics.latest_alerts.map((alert) => (
                        <article className="latest-alert-card" key={alert.alert_id}>
                          <div className="latest-alert-head"><strong>{alert.device_name}</strong><time dateTime={alert.timestamp}>{formatTimestamp(alert.timestamp)}</time></div>
                          <p>{alert.message}</p>
                          <span>{alert.device_id}</span>
                        </article>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </article>
        </section>

        <section className="inventory-section" aria-labelledby="inventory-title">
          <div className="section-heading">
            <div>
              <h2 id="inventory-title">All devices</h2>
              <p>{loading ? 'Loading inventory' : `${devices.length} ${devices.length === 1 ? 'device' : 'devices'} shown`}</p>
            </div>
            {!loading && !error && <span className="live-label"><span />LIVE INVENTORY</span>}
          </div>

          <div className="filter-toolbar">
            <label className="search-control">
              <span className="sr-only">Search devices</span>
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.3" /><path d="m15.5 15.5 4 4" /></svg>
              <input
                type="search"
                value={filters.search}
                onChange={(event) => updateFilter('search', event.target.value)}
                placeholder="Search name or IP address"
                aria-label="Search devices by name or IP address"
              />
            </label>
            <label className="filter-control">
              <span className="sr-only">Filter by status</span>
              <select value={filters.status} onChange={(event) => updateFilter('status', event.target.value as DeviceFilters['status'])} aria-label="Filter by status">
                <option value="">All statuses</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="filter-control">
              <span className="sr-only">Filter by device type</span>
              <select value={filters.deviceType} onChange={(event) => updateFilter('deviceType', event.target.value as DeviceFilters['deviceType'])} aria-label="Filter by device type">
                <option value="">All device types</option>
                <option value="router">Router</option>
                <option value="switch">Switch</option>
                <option value="server">Server</option>
              </select>
            </label>
            {hasActiveFilters && <button className="clear-filters" type="button" onClick={() => setFilters(emptyFilters)}>Clear filters</button>}
          </div>

          {statusError && <p className="form-error status-error" role="alert">{statusError}</p>}

          {loading && <div className="state-panel" role="status"><span className="spinner" />Loading device inventory…</div>}
          {!loading && error && (
            <div className="state-panel error-panel" role="alert">
              <strong>Could not load devices</strong>
              <span>{error}. Check that the FastAPI service is running.</span>
              <button type="button" className="retry-button" onClick={() => setRefreshKey((key) => key + 1)}>Retry</button>
            </div>
          )}
          {!loading && !error && devices.length === 0 && (
            <div className="state-panel empty-panel" role="status">
              {hasActiveFilters ? 'No devices match these filters.' : 'No devices have been registered yet.'}
            </div>
          )}
          {!loading && !error && devices.length > 0 && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Device</th>
                    <th scope="col">Device ID</th>
                    <th scope="col">Type</th>
                    <th scope="col">IP address</th>
                    <th scope="col">Status</th>
                    {user.role === 'admin' && <th scope="col">Admin action</th>}
                  </tr>
                </thead>
                <tbody>
                  {devices.map((device) => (
                    <tr key={device.device_id}>
                      <td className="device-name-cell">
                        <span className={`device-glyph ${device.device_type}`} aria-hidden="true">
                          {device.device_type === 'router' ? 'R' : device.device_type === 'switch' ? 'S' : 'D'}
                        </span>
                        <span>{device.name}</span>
                      </td>
                      <td className="device-id">{device.device_id}</td>
                      <td><span className="type-label">{device.device_type}</span></td>
                      <td className="ip-address">{device.ip_address}</td>
                      <td>
                        <span className={`status-pill ${device.status}`}>
                          <span className="status-dot" />{device.status}
                        </span>
                      </td>
                      {user.role === 'admin' && (
                        <td>
                          <div className="row-status-control">
                            <label className="sr-only" htmlFor={`status-${device.device_id}`}>Set status for {device.name}</label>
                            <select
                              id={`status-${device.device_id}`}
                              value={statusDrafts[device.device_id] ?? device.status}
                              onChange={(event) => setStatusDrafts((drafts) => ({ ...drafts, [device.device_id]: event.target.value as DeviceStatus }))}
                            >
                              <option value="online">Online</option>
                              <option value="offline">Offline</option>
                            </select>
                            <button
                              type="button"
                              disabled={statusSaving === device.device_id || (statusDrafts[device.device_id] ?? device.status) === device.status}
                              onClick={() => void saveDeviceStatus(device)}
                            >
                              {statusSaving === device.device_id ? 'Saving' : 'Save'}
                            </button>
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
      <footer className="app-footer"><span>NETPULSE OPERATIONS</span><span>Inventory synced from local API</span></footer>

      {formOpen && (
        <div className="modal-backdrop">
          <section className="device-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
            <div className="dialog-heading">
              <div><p className="eyebrow">DEVICE REGISTRATION</p><h2 id="dialog-title">Add a device</h2></div>
              <button className="dialog-close" type="button" onClick={() => setFormOpen(false)} aria-label="Close form">×</button>
            </div>
            <form onSubmit={handleRegister}>
              <label className="form-field">
                <span>Device ID</span>
                <input name="device_id" required autoFocus autoComplete="off" placeholder="e.g. RTR-106" />
              </label>
              <label className="form-field">
                <span>Device name</span>
                <input name="name" required maxLength={120} placeholder="e.g. Chennai Edge Router" />
              </label>
              <div className="form-row">
                <label className="form-field">
                  <span>Device type</span>
                  <select name="device_type" required defaultValue="router">
                    <option value="router">Router</option>
                    <option value="switch">Switch</option>
                    <option value="server">Server</option>
                  </select>
                </label>
                <label className="form-field">
                  <span>Initial status</span>
                  <select name="status" defaultValue="online">
                    <option value="online">Online</option>
                    <option value="offline">Offline</option>
                  </select>
                </label>
              </div>
              <label className="form-field">
                <span>IPv4 address</span>
                <input
                  name="ip_address"
                  required
                  inputMode="decimal"
                  autoComplete="off"
                  pattern="^(?:(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])\.){3}(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])$"
                  title="Enter a valid IPv4 address"
                  placeholder="192.168.80.10"
                />
              </label>
              {formError && <p className="form-error" role="alert">{formError}</p>}
              <div className="dialog-actions">
                <button className="cancel-button" type="button" onClick={() => setFormOpen(false)} disabled={submitting}>Cancel</button>
                <button className="submit-button" type="submit" disabled={submitting}>
                  {submitting ? <><span className="spinner small-spinner" />Saving…</> : 'Register device'}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}

function App() {
  const { user, login, logout } = useAuth()
  if (!user) return <LoginPage onLogin={login} />
  return <Dashboard user={user} onLogout={logout} />
}

export default App
