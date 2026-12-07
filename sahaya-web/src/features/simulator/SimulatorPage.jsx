import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { getTabSession, sendChat } from './api.js'
import CallPanel from './CallPanel.jsx'
import ChatMessage from './ChatMessage.jsx'
import DocumentsDialog from './DocumentsDialog.jsx'
import SimulatorIcon from './SimulatorIcon.jsx'
import useBrowserCall from './useBrowserCall.js'
import './simulator.css'

const LOGO = '/img/sahaya-logo.webp'
const WELCOME = 'Hello! I’m Sahaya 👋\nAsk me about replacing an NIC, requesting a birth certificate, or finding a government office. You can type in your language or tap the call button to talk.'
const EXAMPLES = [
  { label: 'Lost NIC', text: 'I lost my NIC. What should I do?' },
  { label: 'උප්පැන්න සහතිකය', text: 'මගේ උප්පැන්න සහතිකයේ පිටපතක් ලබා ගන්නේ කොහොමද?', language: 'si' },
  { label: 'கடவுச்சீட்டு', text: 'புதிய கடவுச்சீட்டுக்கு எப்படி விண்ணப்பிப்பது?', language: 'ta' },
]

function timeLabel() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
}

function newMessage(id, direction, text, extra = {}) {
  return { id, direction, text, stamp: timeLabel(), ...extra }
}

function Clock() {
  const [time, setTime] = useState(timeLabel)

  useEffect(() => {
    const ticker = setInterval(() => setTime(timeLabel()), 15_000)
    return () => clearInterval(ticker)
  }, [])

  return <div className="status" aria-hidden="true">{time}</div>
}

export default function SimulatorPage({ callFirst }) {
  const [sessionId] = useState(getTabSession)
  const [messages, setMessages] = useState(() => [newMessage(0, 'in', WELCOME)])
  const [draft, setDraft] = useState('')
  const [typing, setTyping] = useState(false)
  const [documentsOpen, setDocumentsOpen] = useState(false)
  const nextId = useRef(1)
  const request = useRef(null)
  const chatRef = useRef(null)
  const draftRef = useRef(null)
  const startCallRef = useRef(null)
  const documentsButtonRef = useRef(null)

  const call = useBrowserCall((result) => {
    const message = newMessage(nextId.current++, 'out', '', { call: result })
    setMessages((previous) => [...previous, message])
    requestAnimationFrame(() => startCallRef.current?.focus())
  })
  const calling = Boolean(call.status)

  useEffect(() => () => request.current?.abort(), [])
  useLayoutEffect(() => {
    const chat = chatRef.current
    if (chat) chat.scrollTop = chat.scrollHeight
  }, [messages, typing])
  useLayoutEffect(() => {
    const input = draftRef.current
    if (input) {
      input.style.height = 'auto'
      input.style.height = `${input.scrollHeight}px`
    }
  }, [draft])

  async function send(text, existingId) {
    const question = text.trim()
    if (!question || request.current) return

    const id = existingId ?? nextId.current++
    const controller = new AbortController()
    request.current = controller
    if (existingId === undefined) {
      const outgoing = newMessage(id, 'out', question)
      setMessages((previous) => [...previous, outgoing])
      setDraft('')
    } else {
      setMessages((previous) => previous.filter((entry) => entry.retryId !== existingId))
    }
    setTyping(true)

    try {
      const reply = await sendChat(sessionId, question, controller.signal)
      const incoming = newMessage(nextId.current++, 'in', reply)
      setMessages((previous) => [...previous.map((entry) => entry.id === id ? { ...entry, sent: true } : entry), incoming])
    } catch {
      if (controller.signal.aborted) return
      const error = newMessage(nextId.current++, 'in', 'Couldn’t reach Sahaya. Try again.', { error: true, retryId: id, question })
      setMessages((previous) => [...previous, error])
    } finally {
      request.current = null
      if (!controller.signal.aborted) setTyping(false)
    }
  }

  return (
    <main className="simulator" aria-label="Sahaya web assistant">
      <section className="phone" aria-label="Chat and call Sahaya">
        <div className="conversation" inert={calling ? '' : undefined}>
          <Clock />
          <header>
            <a className="ib" href="/" aria-label="Back to Sahaya home"><SimulatorIcon name="back" /></a>
            <img className="avatar" src={LOGO} alt="" />
            <div className="who"><h1>Sahaya</h1><small>{typing ? 'Typing…' : 'Web assistant'}</small></div>
            <button className="ib call-button" id="callBtn" ref={startCallRef} type="button" aria-label="Voice call" onClick={call.start} autoFocus={callFirst}>
              <SimulatorIcon name="call" />
            </button>
          </header>

          <div id="chat" ref={chatRef} role="log" aria-label="Conversation" aria-relevant="additions">
            <div className="day">Today</div>
            <div className="note">Sahaya helps you prepare. Confirm requirements with the responsible office.</div>
            {messages.map((message, index) => (
              <ChatMessage key={message.id} message={message} first={messages[index - 1]?.direction !== message.direction}
                retry={() => send(message.question, message.retryId)} busy={typing} />
            ))}
            {typing && <div className="typing" aria-label="Sahaya is typing"><span /><span /><span /></div>}
          </div>

          <div className="demo" role="group" aria-label="Assistant shortcuts">
            <button className="vision-open" type="button" ref={documentsButtonRef} aria-haspopup="dialog"
              onClick={() => setDocumentsOpen(true)}>
              <SimulatorIcon name="document" /> Documents
            </button>
            {EXAMPLES.map(({ label, text, language }) => (
              <button type="button" key={label} lang={language} disabled={typing} onClick={() => send(text)}>{label}</button>
            ))}
          </div>

          <form onSubmit={(event) => { event.preventDefault(); void send(draft) }}>
            <div className="input">
              <textarea ref={draftRef} rows="1" placeholder="Message" aria-label="Message" maxLength="2000" value={draft}
                onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    void send(draft)
                  }
                }} />
            </div>
            <button className="fab" type="submit" aria-label="Send message" disabled={!draft.trim() || typing}>
              <SimulatorIcon name="send" />
            </button>
          </form>
          <div className="home-indicator" aria-hidden="true" />
        </div>

        {calling && <CallPanel call={call} logo={LOGO} />}
        {documentsOpen && <DocumentsDialog onClose={() => {
          setDocumentsOpen(false)
          documentsButtonRef.current?.focus()
        }} />}
      </section>
      <audio id="remote" ref={call.audioRef} autoPlay playsInline />
    </main>
  )
}
