import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { getTabSession, sendChat } from './api.js'
import CallPanel from './CallPanel.jsx'
import ChatMessage from './ChatMessage.jsx'
import DocumentsDialog from './DocumentsDialog.jsx'
import AssistantIcon from './AssistantIcon.jsx'
import useBrowserCall from './useBrowserCall.js'
import './assistant.css'

const LOGO = '/img/sahaya-logo.webp'
const EXAMPLES = [
  { label: 'Lost NIC', text: 'I lost my NIC. What should I do?', language: 'en', languageLabel: 'English' },
  { label: 'උප්පැන්න සහතිකය', text: 'මගේ උප්පැන්න සහතිකයේ පිටපතක් ලබා ගන්නේ කොහොමද?', language: 'si', languageLabel: 'සිංහල' },
  { label: 'கடவுச்சீட்டு', text: 'புதிய கடவுச்சீட்டுக்கு எப்படி விண்ணப்பிப்பது?', language: 'ta', languageLabel: 'தமிழ்' },
]

function timeLabel() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
}

function newMessage(id, direction, text, extra = {}) {
  return { id, direction, text, stamp: timeLabel(), ...extra }
}

export default function AssistantPage({ callFirst }) {
  const [sessionId] = useState(getTabSession)
  const [messages, setMessages] = useState([])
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
    <main className="sahaya-assistant" aria-label="Sahaya web assistant">
      <section className="assistant-shell" aria-label="Chat and call Sahaya">
        <div className="conversation" inert={calling ? '' : undefined}>
          <header className="assistant-header">
            <a className="ib" href="/" aria-label="Back to Sahaya home"><AssistantIcon name="back" /></a>
            <img className="avatar" src={LOGO} alt="" />
            <div className="who"><h1>Sahaya</h1><small>{typing ? 'Typing…' : 'Public services assistant'}</small></div>
            <button className="call-button" ref={startCallRef} type="button" onClick={call.start} autoFocus={callFirst}>
              <AssistantIcon name="call" /> <span>Voice call</span>
            </button>
          </header>

          <div className="assistant-feed" ref={chatRef}>
            {messages.length === 0 && (
              <div className="assistant-welcome">
                <h2>How can I help you prepare?</h2>
                <p>Ask about Sri Lankan government services, including what to bring and where to go.</p>
                <ul aria-label="Supported languages">
                  <li lang="en">English</li>
                  <li lang="si">සිංහල</li>
                  <li lang="ta">தமிழ்</li>
                </ul>
              </div>
            )}
            <div className="assistant-messages" role="log" aria-label="Conversation" aria-relevant="additions">
              {messages.map((message, index) => (
                <ChatMessage key={message.id} message={message} first={messages[index - 1]?.direction !== message.direction}
                  retry={() => send(message.question, message.retryId)} busy={typing} />
              ))}
              {typing && <div className="typing" aria-label="Sahaya is typing"><span /><span /><span /></div>}
            </div>
          </div>

          <div className="assistant-dock">
            <div className="assistant-topics" role="group" aria-labelledby="assistant-topics-label">
              <p id="assistant-topics-label">Common questions</p>
              <div className="topic-grid">
                {EXAMPLES.map(({ label, text, language, languageLabel }) => (
                  <button type="button" className="topic" key={language} lang={language} disabled={typing} onClick={() => send(text)}>
                    <span><small>{languageLabel}</small>{label}</span>
                    <AssistantIcon name="forward" />
                  </button>
                ))}
              </div>
            </div>
            <form className="assistant-composer" onSubmit={(event) => { event.preventDefault(); void send(draft) }}>
              <button className="vision-open" type="button" ref={documentsButtonRef} aria-haspopup="dialog"
                onClick={() => setDocumentsOpen(true)}>
                <AssistantIcon name="document" /> <span>Documents</span>
              </button>
              <textarea ref={draftRef} rows="1" placeholder="Ask Sahaya…" aria-label="Message" maxLength="2000" value={draft}
                onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    void send(draft)
                  }
                }} />
              <button className="send-button" type="submit" aria-label="Send message" disabled={!draft.trim() || typing}>
                <AssistantIcon name="send" />
              </button>
            </form>
            <p className="assistant-note">Confirm requirements with the responsible office before you visit.</p>
          </div>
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
