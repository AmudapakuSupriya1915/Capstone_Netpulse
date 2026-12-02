import { useEffect, useState } from 'react'
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Boxes,
  CircleAlert,
  Network,
  Plus,
  RefreshCw,
  Router,
  Search,
  Server,
} from 'lucide-react'
import { listDevices, type Device, type DeviceStatus, type DeviceType } from './api'
import DeviceForm from './DeviceForm'
import './dashboard.css'

type InventoryState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; devices: Device[]; updatedAt: Date }

function App() {
  const [inventory, setInventory] = useState<InventoryState>({ kind: 'loading' })
  const [refresh, setRefresh] = useState(0)
  const [showForm, setShowForm] = useState(false)
  const [success, setSuccess] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<DeviceStatus | ''>('')
  const [deviceType, setDeviceType] = useState<DeviceType | ''>('')
  const [filteredInventory, setFilteredInventory] = useState<InventoryState>({ kind: 'loading' })
  const hasFilters = Boolean(search.trim() || status || deviceType)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setInventory({ kind: 'loading' })
      try {
        const devices = await listDevices(controller.signal)
        if (!controller.signal.aborted) setInventory({ kind: 'ready', devices, updatedAt: new Date() })
      } catch {
        if (!controller.signal.aborted) setInventory({ kind: 'error' })
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [refresh])

  useEffect(() => {
    if (!hasFilters) return
    const controller = new AbortController()

    async function loadFilteredDevices() {
      setFilteredInventory({ kind: 'loading' })
      try {
        const devices = await listDevices(controller.signal, { search, status, device_type: deviceType })
        if (!controller.signal.aborted) setFilteredInventory({ kind: 'ready', devices, updatedAt: new Date() })
      } catch {
        if (!controller.signal.aborted) setFilteredInventory({ kind: 'error' })
      }
    }

    void loadFilteredDevices()
    return () => controller.abort()
  }, [search, status, deviceType, hasFilters, refresh])

  const devices = inventory.kind === 'ready' ? inventory.devices : []
  const displayedInventory = hasFilters ? filteredInventory : inventory
  const displayedDevices = displayedInventory.kind === 'ready' ? displayedInventory.devices : []
  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter((device) => device.status === 'offline').length
  const value = (count: number) => inventory.kind === 'ready' ? count : '--'

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Activity size={21} strokeWidth={2.2} /></div>
          <div><h1>NetPulse</h1><span>NETWORK OPERATIONS</span></div>
        </div>
        <div className="side-section-label">WORKSPACE</div>
        <div className="side-active" aria-current="page"><Boxes size={17} /> Inventory <span>01</span></div>
        <div className="side-bottom"><span className="side-dot" /> Operations workspace</div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><span className="separator">/</span><strong>Inventory</strong></div>
          <div className="topbar-label"><span className="topbar-dot" /> NETWORK OPERATIONS</div>
        </header>

        <main className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow"><span /> NETWORK OVERVIEW</div>
              <h2>Device inventory</h2>
              <p>Your network, at a glance.</p>
            </div>
            <div className="heading-actions">
              <button className="refresh-button" type="button" onClick={() => setRefresh((current) => current + 1)} disabled={inventory.kind === 'loading'} title="Refresh inventory">
                <RefreshCw size={16} aria-hidden="true" /> <span>Refresh</span>
              </button>
              <button className="primary-button" type="button" onClick={() => { setSuccess(''); setShowForm(true) }}><Plus size={16} aria-hidden="true" /> Add Device</button>
            </div>
          </div>

          {success && <div className="success-message" role="status">{success}</div>}
          {showForm && <DeviceForm onClose={() => setShowForm(false)} onSuccess={(name) => { setShowForm(false); setSuccess(`${name} added successfully.`); setRefresh((current) => current + 1) }} />}

          <section className="metrics" aria-label="Device summary">
            <article className="metric metric-total">
              <div className="metric-top"><span>Total Devices</span><span className="metric-icon total-icon"><Network size={18} /></span></div>
              <div className="metric-value">{value(devices.length)}</div>
              <div className="metric-foot"><span className="metric-mini-dot" /> Registered devices</div>
            </article>
            <article className="metric">
              <div className="metric-top"><span>Online Devices</span><span className="metric-icon online-icon"><ArrowUpRight size={19} /></span></div>
              <div className="metric-value">{value(onlineCount)}</div>
              <div className="metric-foot"><span className="status-dot online" /> Online</div>
            </article>
            <article className="metric">
              <div className="metric-top"><span>Offline Devices</span><span className="metric-icon offline-icon"><ArrowDownRight size={19} /></span></div>
              <div className="metric-value">{value(offlineCount)}</div>
              <div className="metric-foot"><span className="status-dot offline" /> Offline</div>
            </article>
          </section>
          {inventory.kind === 'error' && hasFilters && <div className="summary-error" role="alert">Could not load inventory totals. <button type="button" onClick={() => setRefresh((current) => current + 1)}>Try again</button></div>}

          <section className="inventory" aria-labelledby="inventory-title">
            <div className="inventory-heading">
              <div><div className="section-label">ALL DEVICES</div><h3 id="inventory-title">Inventory <span className="count-badge">{displayedInventory.kind === 'ready' ? displayedDevices.length : '--'}</span></h3></div>
              <div className="updated">{displayedInventory.kind === 'ready' ? `Updated ${displayedInventory.updatedAt.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}` : 'Device list'}</div>
            </div>

            <div className="inventory-controls">
              <label className="search-control"><span className="visually-hidden">Search devices</span><Search size={16} aria-hidden="true" /><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search devices" /></label>
              <label className="filter-control"><span>Status</span><select value={status} onChange={(event) => setStatus(event.target.value as DeviceStatus | '')}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select></label>
              <label className="filter-control"><span>Device type</span><select value={deviceType} onChange={(event) => setDeviceType(event.target.value as DeviceType | '')}><option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
              <button type="button" className="clear-filters" disabled={!hasFilters} onClick={() => { setSearch(''); setStatus(''); setDeviceType('') }}>Clear filters</button>
            </div>

            {displayedInventory.kind === 'loading' && <div className="state-message" role="status">Loading devices...</div>}
            {displayedInventory.kind === 'error' && <div className="state-message error-state" role="alert"><CircleAlert size={20} /><div><strong>Could not load devices</strong><p>Check that the API is running, then try again.</p></div><button type="button" onClick={() => setRefresh((current) => current + 1)}>Try again</button></div>}
            {displayedInventory.kind === 'ready' && displayedDevices.length === 0 && <div className="state-message" role="status">{hasFilters ? 'No devices match your filters.' : 'No devices registered yet.'}</div>}
            {displayedInventory.kind === 'ready' && displayedDevices.length > 0 && (
              <div className="table-scroll">
                <table>
                  <thead><tr><th scope="col">Device</th><th scope="col">Device ID</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
                  <tbody>{displayedDevices.map((device) => (
                    <tr key={device.device_id}>
                      <td><div className="device-name"><span className="device-icon">{device.device_type === 'server' ? <Server size={17} /> : <Router size={17} />}</span><strong>{device.name}</strong></div></td>
                      <td className="device-id">{device.device_id}</td>
                      <td><span className="type-label">{device.device_type}</span></td>
                      <td className="ip-address">{device.ip_address}</td>
                      <td><span className={`status-pill ${device.status}`}><span className={`status-dot ${device.status}`} />{device.status === 'online' ? 'Online' : 'Offline'}</span></td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
            {displayedInventory.kind === 'ready' && <div className="table-footer"><span>Showing {displayedDevices.length} {displayedDevices.length === 1 ? 'device' : 'devices'}</span><span>NetPulse inventory</span></div>}
          </section>
          <footer className="page-footer"><span>NETPULSE / NETWORK OPERATIONS</span><span>DEVICE INVENTORY</span></footer>
        </main>
      </div>
    </div>
  )
}

export default App