export function formatCurrency(amount, currency = '₹') {
  const num = Number(amount || 0)
  return `${currency}${num.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}

export function formatDate(isoStr) {
  if (!isoStr) return 'Not specified'
  const d = new Date(isoStr)
  if (Number.isNaN(d.getTime())) return isoStr
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export function formatDateTime(isoStr) {
  if (!isoStr) return '—'
  const d = new Date(isoStr)
  if (Number.isNaN(d.getTime())) return isoStr
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function extractErrorMessage(err, fallback = 'Authentication error. Please try again.') {
  // Backend structured detail message (e.g., 400, 401, 403, 404, 409, 422, 503)
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((d) => {
        const msg = (d?.msg || '').replace(/^Value error,\s*/i, '')
        return msg || 'Invalid input'
      })
      .join(', ')
  }

  // No HTTP response at all (connection refused, CORS failure, timeout, offline)
  if (!err?.response) {
    if (err?.code === 'ECONNABORTED') {
      return 'Server connection error: request timed out waiting for the BriefReady API.'
    }
    return 'Server connection error: cannot connect to the BriefReady backend API (port 8000).'
  }

  // Vite dev proxy returns 500/502/504 without JSON detail when backend port 8000 is down
  const status = err.response.status
  if (status === 502 || status === 504 || (status === 500 && !detail)) {
    return 'Server connection error: backend server on port 8000 is not responding.'
  }
  if (status === 503) {
    return 'Server connection error: database is unavailable. Verify MongoDB is running on port 27017.'
  }
  if (status === 401) {
    return 'Authentication error. Please sign in again.'
  }

  return err?.message || fallback
}
