import { useEffect, useState } from 'react'
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Boxes,
  CircleAlert,
  LogOut,
  Network,
  Moon,
  Pencil,
  Radio,
  Plus,
  RefreshCw,
  Router,
  Search,
  Server,
  Sun,
} from 'lucide-react'
import { getAccess, listAlerts, listDevices, probeDevice, requestAccess, updateStatus, type Access, type Alert, type AuthUser, type Device, type DeviceStatus, type DeviceType } from './api'
import DeviceForm from './DeviceForm'
import LoginPage from './LoginPage'
import { useAuth } from './AuthContext'
import './dashboard.css'
import './midnight-theme.css'

type InventoryState =
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'ready'; devices: Device[]; updatedAt: Date }

function DashboardApp({ user, logout }: { user: AuthUser; logout: () => void }) {
  const [inventory, setInventory] = useState<InventoryState>({ kind: 'loading' })
  const [refresh, setRefresh] = useState(0)
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState<Device | undefined>()
  const [access, setAccess] = useState<Access>({ can_edit: user.can_edit, is_admin: user.is_admin, request_status: user.request_status })
  const [theme, setTheme] = useState<'light' | 'dark'>(() => localStorage.getItem('netpulse-midnight-theme') === 'light' ? 'light' : 'dark')
  const [success, setSuccess] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState('')
  const [alerts, setAlerts] = useState<Alert[] | null>(null)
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
      } catch (error) {
        if (!controller.signal.aborted) setInventory({ kind: 'error', message: error instanceof Error ? error.message : 'Could not load devices.' })
      }
    }

    void loadDevices()
    void listAlerts(controller.signal).then(setAlerts).catch(() => { if (!controller.signal.aborted) setAlerts(null) })
    if (import.meta.env.MODE !== 'fastapi') {
      void getAccess(controller.signal).then(setAccess).catch(() => { if (!controller.signal.aborted) setAccess({ can_edit: false, is_admin: false, request_status: null }) })
    }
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
      } catch (error) {
        if (!controller.signal.aborted) setFilteredInventory({ kind: 'error', message: error instanceof Error ? error.message : 'Could not load devices.' })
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
  const duplicateIps = new Set(devices.filter((device, index) => devices.findIndex((other) => other.ip_address === device.ip_address) !== index).map((device) => device.ip_address))

  function toggleTheme() {
    const next = theme === 'light' ? 'dark' : 'light'
    setTheme(next)
    localStorage.setItem('netpulse-midnight-theme', next)
  }

  async function handleAction(device: Device, action: 'status' | 'probe') {
    setBusy(device.device_id)
    setSuccess('')
    setActionError('')
    try {
      if (action === 'status') {
        await updateStatus(device.device_id, device.status === 'online' ? 'offline' : 'online')
        setSuccess(`${device.name} status updated.`)
        setRefresh((current) => current + 1)
      } else {
        await probeDevice(device.device_id)
        setSuccess(`Simulated probe: ${device.name} is reachable. No real network check was performed.`)
      }
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'Action failed.')
    } finally {
      setBusy('')
    }
  }

  async function handleRequestAccess() {
    setActionError('')
    try { setAccess(await requestAccess()) }
    catch (error) { setActionError(error instanceof Error ? error.message : 'Could not request access.') }
  }

  return (
    <div className="app-shell" data-theme={theme}>
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Activity size={21} strokeWidth={2.2} /></div>
          <div><h1>NetPulse</h1><span>NETWORK OPERATIONS</span></div>
        </div>
        <div className="side-section-label">WORKSPACE</div>
        <div className="side-active" aria-current="page"><Boxes size={17} /> Inventory <span>01</span></div>
        {import.meta.env.MODE !== 'fastapi' && access.is_admin && <><a className="side-link" href="/admin/">Administration</a><a className="side-link" href="/admin/devices/editaccessrequest/">Access requests</a></>}
        <div className="account-summary"><strong>{user.username}</strong><span>{user.role}</span></div>
        <button className="side-link side-button" type="button" onClick={() => void logout()}><LogOut size={15} /> Sign out</button>
        <div className="side-bottom"><span className="side-dot" /> Operations workspace</div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><span className="separator">/</span><strong>Inventory</strong></div>
          <div className="topbar-tools"><div className="topbar-label"><span className="topbar-dot" /> NETWORK OPERATIONS</div><button className="icon-button theme-toggle" type="button" onClick={toggleTheme} title={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'} aria-label={theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'}>{theme === 'light' ? <Moon size={18} /> : <Sun size={18} />}</button></div>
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
              {access.can_edit && <button className="primary-button" type="button" onClick={() => { setSuccess(''); setEditing(undefined); setShowForm(true) }}><Plus size={16} aria-hidden="true" /> Add Device</button>}
            </div>
          </div>

          {success && <div className="success-message" role="status">{success}</div>}
          {actionError && <div className="form-error action-error" role="alert">{actionError}</div>}
          {showForm && <DeviceForm device={editing} devices={devices} onClose={() => setShowForm(false)} onSuccess={(name) => { setShowForm(false); setSuccess(`${name} ${editing ? 'updated' : 'added'} successfully.`); setRefresh((current) => current + 1) }} />}
          {!access.can_edit && <div className="access-notice"><div><strong>Read-only access</strong><span>{import.meta.env.MODE === 'fastapi' ? 'Viewer accounts can monitor inventory but cannot make changes.' : access.request_status === 'pending' ? 'Your editing request is awaiting administrator review.' : access.request_status === 'denied' ? 'Your previous request was declined.' : 'Editing access requires administrator approval.'}</span></div>{import.meta.env.MODE !== 'fastapi' && access.request_status !== 'pending' && <button type="button" className="refresh-button" onClick={() => void handleRequestAccess()}>Request editing access</button>}</div>}
          {duplicateIps.size > 0 && <div className="duplicate-notice" role="alert">Duplicate IP addresses found in existing inventory. An editor must assign a unique address to each affected device.</div>}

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
              {inventory.kind === 'ready' && devices.length > 0 && <progress className="availability-progress" aria-label="Online devices" value={onlineCount} max={devices.length} />}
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
            {displayedInventory.kind === 'error' && <div className="state-message error-state" role="alert"><CircleAlert size={20} /><div><strong>Could not load devices</strong><p>{displayedInventory.message}</p></div><button type="button" onClick={() => setRefresh((current) => current + 1)}>Try again</button></div>}
            {displayedInventory.kind === 'ready' && displayedDevices.length === 0 && <div className="state-message" role="status">{hasFilters ? 'No devices match your filters.' : 'No devices registered yet.'}</div>}
            {displayedInventory.kind === 'ready' && displayedDevices.length > 0 && (
              <div className="table-scroll">
                <table>
                  <thead><tr><th scope="col">Device</th><th scope="col">Device ID</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Location</th><th scope="col">Status</th><th scope="col">Actions</th></tr></thead>
                  <tbody>{displayedDevices.map((device) => (
                    <tr key={device.device_id}>
                      <td><div className="device-name"><span className="device-icon">{device.device_type === 'server' ? <Server size={17} /> : <Router size={17} />}</span><strong>{device.name}</strong></div></td>
                      <td className="device-id">{device.device_id}</td>
                      <td><span className="type-label">{device.device_type}</span></td>
                      <td className="ip-address">{device.ip_address}{duplicateIps.has(device.ip_address) && <span className="duplicate-label">Duplicate</span>}</td>
                      <td>{device.location}</td>
                      <td><span className={`status-pill ${device.status}`}><span className={`status-dot ${device.status}`} />{device.status === 'online' ? 'Online' : 'Offline'}</span></td>
                      <td><div className="row-actions"><button className="icon-button" type="button" title="Run simulated probe" aria-label={`Run simulated probe for ${device.name}`} disabled={!!busy} onClick={() => void handleAction(device, 'probe')}><Radio size={17} /></button>{access.can_edit && <><button className="icon-button" type="button" title="Edit device" aria-label={`Edit ${device.name}`} onClick={() => { setEditing(device); setShowForm(true) }}><Pencil size={17} /></button><button className="status-action" type="button" disabled={!!busy} onClick={() => void handleAction(device, 'status')}>Mark {device.status === 'online' ? 'offline' : 'online'}</button></>}</div></td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
            )}
            {displayedInventory.kind === 'ready' && <div className="table-footer"><span>Showing {displayedDevices.length} {displayedDevices.length === 1 ? 'device' : 'devices'}</span><span>NetPulse inventory</span></div>}
          </section>
          <section className="alerts-section" aria-labelledby="alerts-title">
            <div className="inventory-heading"><div><div className="section-label">EVENT HISTORY</div><h3 id="alerts-title">Recent alerts</h3></div></div>
            {alerts === null ? <div className="state-message">Alerts unavailable.</div> : alerts.length === 0 ? <div className="state-message">No offline alerts yet.</div> : <ul className="alert-list">{alerts.map((alert, index) => <li key={`${alert.device_id}-${alert.timestamp}-${index}`}><CircleAlert size={17} /><div><strong>{alert.message}</strong><span>{alert.device_id}</span></div><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></li>)}</ul>}
          </section>
          <footer className="page-footer"><span>NETPULSE / NETWORK OPERATIONS</span><span>DEVICE INVENTORY</span></footer>
        </main>
      </div>
    </div>
  )
}

function App() {
  const { user, ready, logout } = useAuth()
  if (!ready) return <div className="auth-loading" role="status">Checking session...</div>
  return user ? <DashboardApp user={user} logout={logout} /> : <LoginPage />
}

export default App