export class ApiError extends Error {
  constructor(message, status) { super(message); this.name='ApiError'; this.status=status }
}

export function detailText(detail) {
  if (typeof detail === 'string') return detail.replaceAll('_', ' ')
  if (Array.isArray(detail)) return detail.map(item => item.msg || 'Invalid input').join('; ')
  return 'The request could not be completed.'
}

export function makeClient(token='', onUnauthorized=()=>{}, fetcher=globalThis.fetch) {
  return async (path, { method='GET', body, signal, blob=false, accept }={}) => {
    if (globalThis.navigator?.onLine === false) throw new ApiError('You are offline. Reconnect to MetroFlex before continuing.', 0)
    const headers = { Accept: accept || (blob ? 'image/svg+xml' : 'application/json') }
    if (token) headers.Authorization = 'Bearer ' + token
    if (body !== undefined) headers['Content-Type']='application/json'
    let response
    try {
      response = await fetcher('/api'+path, {
        method, headers, signal,
        ...(body !== undefined ? {body:JSON.stringify(body)} : {}),
        cache:'no-store'
      })
    } catch (error) {
      if (error.name==='AbortError') throw error
      throw new ApiError('Cannot reach MetroFlex. Check that FastAPI is running on port 8000.', 0)
    }
    if (!response.ok) {
      let detail
      try { detail=(await response.json()).detail } catch {}
      if (response.status===401 && token) onUnauthorized()
      throw new ApiError(detailText(detail),response.status)
    }
    return blob ? response.blob() : response.json()
  }
}

export const money = paise => new Intl.NumberFormat('en-IN',{
  style:'currency', currency:'INR', minimumFractionDigits:0, maximumFractionDigits:2
}).format(paise/100)
export const active = ticket => ['issued','entered'].includes(ticket?.status) &&
  new Date(ticket.expires_at).getTime()>Date.now() &&
  (ticket.status!=='entered' || (ticket.entered_at && Date.now()-new Date(ticket.entered_at).getTime()<=120*60000))
export const stationName = (stations,id) => stations.find(s=>s.id===id)?.name || 'Station '+id
export const shortId = id => id?.slice(0,8).toUpperCase() || '—'
export const timestamp = value => value ? new Date(value).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'}) : '—'
export const newReference = () => crypto.randomUUID()
