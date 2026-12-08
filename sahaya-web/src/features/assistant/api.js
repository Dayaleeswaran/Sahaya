const SESSION_KEY = 'sahaya-web-session'
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i

export function getTabSession() {
  const createSession = () => {
    const bytes = crypto.getRandomValues(new Uint8Array(16))
    bytes[6] = (bytes[6] & 0x0f) | 0x40
    bytes[8] = (bytes[8] & 0x3f) | 0x80
    const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
    return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
  }

  try {
    const saved = sessionStorage.getItem(SESSION_KEY)
    if (saved && UUID.test(saved)) return saved

    const session = createSession()
    sessionStorage.setItem(SESSION_KEY, session)
    return session
  } catch {
    return createSession()
  }
}

async function post(path, body, signal) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!response.ok) throw new Error(`Sahaya request failed (${response.status})`)
  return response.json()
}

export async function sendChat(sessionId, message, signal) {
  const { reply, details } = await post('/api/chat', { session_id: sessionId, message }, signal)
  if (typeof reply !== 'string' || !reply.trim()) throw new Error('Empty chat response')
  // details: what the answer was based on (service record, office, or options), for the side panel
  return { reply, details: details && typeof details === 'object' ? details : null }
}

const FALLBACK_ICE = [{ urls: 'stun:stun.l.google.com:19302' }]

// STUN + TURN from the API. TURN relays the audio when mobile data (carrier NAT) blocks a direct path.
export async function getIceServers(signal) {
  try {
    const response = await fetch('/api/calls/ice', { signal })
    if (!response.ok) return FALLBACK_ICE
    const { iceServers } = await response.json()
    return Array.isArray(iceServers) && iceServers.length ? iceServers : FALLBACK_ICE
  } catch {
    return FALLBACK_ICE
  }
}

export function exchangeOffer(offer, signal) {
  return post('/api/calls/offer', { sdp: offer.sdp, type: offer.type }, signal)
}

export function closePeer(peerId) {
  if (!peerId) return
  void fetch(`/api/calls/${encodeURIComponent(peerId)}`, {
    method: 'DELETE',
    keepalive: true,
  }).catch(() => {})
}
