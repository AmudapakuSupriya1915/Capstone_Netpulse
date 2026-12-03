const locationCodes: Record<string, string> = {
  chennai: 'chn', bangalore: 'bgl', banglore: 'bgl', bengaluru: 'bgl',
  mumbai: 'mmb', hyderabad: 'hyd', coimbatore: 'cbe',
}

function slug(value: string): string {
  return value.normalize('NFKD').replace(/[^\p{ASCII}]/gu, '').toLowerCase()
    .replace(/[^a-z0-9_\s-]/g, '').trim().replace(/[-\s]+/g, '-').replace(/^[-_]+|[-_]+$/g, '')
}

export function locationCode(location: string): string {
  const key = slug(location)
  return locationCodes[key] ?? key.replace(/[^a-z]/g, '').slice(0, 3)
}
