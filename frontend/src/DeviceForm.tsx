import { useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import { editDevice, registerDevice, type Device, type DeviceType } from './api'
import { locationCode } from './naming'

type Props = {
  onClose: () => void
  onSuccess: (name: string) => void
  device?: Device
  devices: Device[]
}

const ipv4Pattern = '(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])(\\.(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])){3}'

export default function DeviceForm({ onClose, onSuccess, device: existing, devices }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [deviceId, setDeviceId] = useState(existing?.device_id ?? '')
  const [ipAddress, setIpAddress] = useState(existing?.ip_address ?? '')
  const [name, setName] = useState(existing?.name ?? '')
  const [location, setLocation] = useState(existing?.location ?? '')
  const [deviceType, setDeviceType] = useState<DeviceType>(existing?.device_type ?? 'router')
  const duplicateIp = devices.some((device) => device.device_id !== existing?.device_id && device.ip_address === ipAddress.trim())
  const duplicateId = !!deviceId && deviceId !== existing?.device_id && devices.some((device) => device.device_id.toUpperCase() === deviceId.trim().toUpperCase())
  const typeCodes = { router: 'RTR', switch: 'SW', server: 'SRV' }
  const code = locationCode(location).toUpperCase()
  const structuredId = /^[A-Z]{3}-(RTR|SW|SRV)-[0-9]{1,12}$/i.test(deviceId)
  const expectedPrefix = code.length === 3 ? `${code}-${typeCodes[deviceType]}-` : ''
  const idMismatch = structuredId && !!expectedPrefix && !deviceId.toUpperCase().startsWith(expectedPrefix)

  useEffect(() => {
    dialogRef.current?.showModal()
  }, [])

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    const form = new FormData(event.currentTarget)
    const device = {
      device_id: deviceId === existing?.device_id ? deviceId : deviceId.trim().toUpperCase(),
      name: String(form.get('name')).trim(),
      device_type: form.get('device_type') as DeviceType,
      ip_address: String(form.get('ip_address')).trim(),
      location: String(form.get('location')).trim(),
    }
    if (!device.device_id || !device.name) {
      setError('Device ID and name are required.')
      return
    }
    if (duplicateIp) {
      setError('IP address is already assigned to another device.')
      return
    }
    if (duplicateId) {
      setError('Device ID already exists.')
      return
    }
    if (idMismatch) {
      setError(`Device ID must start with ${expectedPrefix} for this location and type.`)
      return
    }
    setError('')
    setSubmitting(true)
    try {
      if (existing) await editDevice(existing.device_id, device)
      else await registerDevice(device)
      onSuccess(device.name)
    } catch (failure) {
      setError(failure instanceof TypeError ? 'Cannot connect to the API. Please try again.' : failure instanceof Error ? failure.message : 'Could not register the device.')
      setSubmitting(false)
    }
  }

  return (
    <dialog ref={dialogRef} className="device-dialog" aria-labelledby="form-title" onCancel={(event) => { event.preventDefault(); if (!submitting) onClose() }}>
      <div className="dialog-heading">
        <div><div className="section-label">DEVICE INVENTORY</div><h2 id="form-title">{existing ? 'Edit device' : 'Add device'}</h2></div>
        <button type="button" className="icon-button" onClick={onClose} disabled={submitting} aria-label="Close form" title="Close"><X size={19} /></button>
      </div>
      <form onSubmit={handleSubmit}>
        <label>Device ID<input name="device_id" maxLength={20} pattern={existing && deviceId === existing.device_id && !structuredId ? undefined : '[A-Za-z]{3}-(RTR|SW|SRV)-[0-9]{1,12}'} title="Use location-type-number, such as CHN-RTR-101" required autoFocus value={deviceId} onChange={(event) => setDeviceId(event.target.value.toUpperCase())} aria-label="Device ID" aria-describedby="device-id-hint" aria-invalid={duplicateId || idMismatch} placeholder="e.g. CHN-RTR-101" /><span className="field-hint" id="device-id-hint">{expectedPrefix ? `Location and type: ${expectedPrefix}number` : 'Location-type-number, e.g. CHN-RTR-101'}</span></label>
        {duplicateId && <div className="form-error" role="alert">Device ID already exists.</div>}
        {idMismatch && <div className="form-error" role="alert">Device ID must start with {expectedPrefix} for this location and type.</div>}
        <label>Device name<input name="name" maxLength={100} required value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Chennai Core Router" /></label>
        <label>Device type<select name="device_type" value={deviceType} onChange={(event) => setDeviceType(event.target.value as DeviceType)} required><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
        <label>IP address<input name="ip_address" required inputMode="decimal" pattern={ipv4Pattern} title="Enter a valid IPv4 address" placeholder="e.g. 192.168.80.10" value={ipAddress} onChange={(event) => setIpAddress(event.target.value)} aria-invalid={duplicateIp} /></label>
        {duplicateIp && <div className="form-error" role="alert">IP address is already assigned to another device.</div>}
        <label>Location<input name="location" maxLength={100} required value={location} onChange={(event) => setLocation(event.target.value)} placeholder="e.g. Chennai" /></label>
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="form-actions"><button type="button" className="refresh-button" onClick={onClose} disabled={submitting}>Cancel</button><button type="submit" className="primary-button" disabled={submitting || duplicateId || duplicateIp || idMismatch}>{submitting ? 'Saving...' : existing ? 'Save changes' : 'Add device'}</button></div>
      </form>
    </dialog>
  )
}