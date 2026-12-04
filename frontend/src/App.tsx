import { useEffect, useState } from 'react'
import './App.css'

type DeviceStatus = 'online' | 'offline'
type DeviceType = 'router' | 'switch' | 'server'

type Device = {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setLoading(true)
      setError(null)
      try {
        const response = await fetch('/api/devices', { signal: controller.signal })
        if (!response.ok) throw new Error(`Device request failed (${response.status})`)
        setDevices((await response.json()) as Device[])
      } catch (requestError) {
        if (requestError instanceof DOMException && requestError.name === 'AbortError') return
        setError(requestError instanceof Error ? requestError.message : 'Unable to load devices')
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [refreshKey])

  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter((device) => device.status === 'offline').length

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
          <span className="environment-label">LOCAL</span>
        </div>
      </header>

      <main className="main-content">
        <section className="page-heading" aria-labelledby="page-title">
          <div>
            <p className="eyebrow">FLEET OVERVIEW</p>
            <h1 id="page-title">Device inventory</h1>
            <p className="page-description">Live status across registered network infrastructure.</p>
          </div>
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
        </section>

        <section className="summary-grid" aria-label="Device summary">
          <article className="summary-item summary-total">
            <div className="summary-label"><span className="summary-icon inventory-icon" aria-hidden="true">▤</span>Total devices</div>
            <div className="summary-value">{loading ? '—' : devices.length}</div>
            <div className="summary-foot">Registered in NetPulse</div>
          </article>
          <article className="summary-item summary-online">
            <div className="summary-label"><span className="summary-icon online-icon" aria-hidden="true">●</span>Online</div>
            <div className="summary-value">{loading ? '—' : onlineCount}</div>
            <div className="summary-foot">Devices responding</div>
          </article>
          <article className="summary-item summary-offline">
            <div className="summary-label"><span className="summary-icon offline-icon" aria-hidden="true">◌</span>Offline</div>
            <div className="summary-value">{loading ? '—' : offlineCount}</div>
            <div className="summary-foot">Devices needing attention</div>
          </article>
        </section>

        <section className="inventory-section" aria-labelledby="inventory-title">
          <div className="section-heading">
            <div>
              <h2 id="inventory-title">All devices</h2>
              <p>{loading ? 'Loading inventory' : `${devices.length} ${devices.length === 1 ? 'device' : 'devices'} in inventory`}</p>
            </div>
            {!loading && !error && <span className="live-label"><span />LIVE INVENTORY</span>}
          </div>

          {loading && <div className="state-panel" role="status"><span className="spinner" />Loading device inventory…</div>}
          {!loading && error && (
            <div className="state-panel error-panel" role="alert">
              <strong>Could not load devices</strong>
              <span>{error}. Check that the FastAPI service is running.</span>
              <button type="button" className="retry-button" onClick={() => setRefreshKey((key) => key + 1)}>Retry</button>
            </div>
          )}
          {!loading && !error && devices.length === 0 && (
            <div className="state-panel empty-panel" role="status">No devices have been registered yet.</div>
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
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
      <footer className="app-footer"><span>NETPULSE OPERATIONS</span><span>Inventory synced from local API</span></footer>
    </div>
  )
}

export default App
