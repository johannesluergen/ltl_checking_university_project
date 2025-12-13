export const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

function buildErrorMessage(status, body) {
  if (status >= 500) {
    return 'Unexpected server error. Please try again later.'
  }

  if (status === 422 && Array.isArray(body?.detail)) {
    return body.detail
      .map((item) => {
        const loc = Array.isArray(item.loc) ? item.loc.join('.') : item.loc || ''
        const msg = item.msg || item.detail || ''
        return [loc, msg].filter(Boolean).join(': ')
      })
      .join('; ')
  }

  if (body?.detail) {
    if (typeof body.detail === 'string') return body.detail
    return JSON.stringify(body.detail)
  }

  if (typeof body === 'string' && body) return body

  return `Request failed with status ${status}`
}

export async function apiRequest(url, options = {}) {
  const resp = await fetch(url, options)
  const contentType = resp.headers.get('content-type') || ''
  let payload = null

  if (contentType.includes('application/json')) {
    payload = await resp.json().catch(() => null)
  } else {
    payload = await resp.text().catch(() => null)
  }

  if (!resp.ok) {
    const message = buildErrorMessage(resp.status, payload)
    const error = new Error(message)
    error.status = resp.status
    error.payload = payload
    throw error
  }

  return payload
}
