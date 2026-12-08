const TOKEN_KEY = 'sahaya-officer-token'

export function getToken() {
  try { return sessionStorage.getItem(TOKEN_KEY) } catch { return null }
}

export function setToken(token) {
  try {
    if (token) sessionStorage.setItem(TOKEN_KEY, token)
    else sessionStorage.removeItem(TOKEN_KEY)
  } catch { /* private mode */ }
}

export class OfficerError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(method, path, body) {
  const token = getToken()
  const response = await fetch(`/api/officer${path}`, {
    method,
    headers: {
      ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  let data = null
  try { data = await response.json() } catch { /* empty body */ }
  if (!response.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail
      : Array.isArray(detail) ? detail.map((d) => `${(d.loc || []).slice(1).join(' → ')}: ${d.msg}`).join('; ')
        : `Request failed (${response.status})`
    throw new OfficerError(message, response.status)
  }
  return data
}

export const officerApi = {
  status: () => request('GET', '/status'),
  login: (password) => request('POST', '/login', { password }),
  records: () => request('GET', '/records'),
  record: (id) => request('GET', `/records/${encodeURIComponent(id)}`),
  save: (id, fields) => request('PUT', `/records/${encodeURIComponent(id)}`, fields),
  create: (fields) => request('POST', '/records', fields),
  approve: (id) => request('POST', `/records/${encodeURIComponent(id)}/approve`),
  unapprove: (id) => request('POST', `/records/${encodeURIComponent(id)}/unapprove`),
  testSearch: (query, lang) => request('POST', '/test-search', { query, lang }),
  draftFromNotice: (payload) => request('POST', '/draft-from-notice', payload),
}
