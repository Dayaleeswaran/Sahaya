import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { getTabSession, sendChat } from './api.js'
import CallPanel from './CallPanel.jsx'
import ChatMessage from './ChatMessage.jsx'
import DocumentsDialog from './DocumentsDialog.jsx'
import AssistantIcon from './AssistantIcon.jsx'
import useBrowserCall from './useBrowserCall.js'
import ServicePanel from '../service-panel/ServicePanel.jsx'
import PanelIcon from '../service-panel/PanelIcon.jsx'
import './assistant.css'

const LOGO = '/img/sahaya-logo.webp'
const PANEL_KEY = 'sahaya-web-panel'

// Quick replies in each language. The citizen can switch with the language chips under the greeting.
const LANGUAGES = {
  en: {
    label: 'English',
    placeholder: 'Ask Sahaya…',
    quick: [
      { label: 'Lost NIC', text: 'I lost my NIC. What should I do?' },
      { label: 'New passport', text: 'How do I apply for a new passport?' },
      { label: 'Birth certificate', text: 'How do I get a copy of my birth certificate?' },
      { label: 'Driving licence', text: 'How do I renew my driving licence?' },
      { label: 'Find my office', text: 'Which Divisional Secretariat office should I go to?' },
    ],
  },
  si: {
    label: 'සිංහල',
    placeholder: 'සහායගෙන් අහන්න…',
    quick: [
      { label: 'NIC නැති වුණා', text: 'මගේ ජාතික හැඳුනුම්පත නැති වුණා. මොකද කරන්න ඕනේ?' },
      { label: 'ගමන් බලපත්‍රය', text: 'අලුත් ගමන් බලපත්‍රයක් ගන්නේ කොහොමද?' },
      { label: 'උප්පැන්න සහතිකය', text: 'මගේ උප්පැන්න සහතිකයේ පිටපතක් ලබා ගන්නේ කොහොමද?' },
      { label: 'රියදුරු බලපත්‍රය', text: 'රියදුරු බලපත්‍රය අලුත් කරන්නේ කොහොමද?' },
      { label: 'මගේ කාර්යාලය', text: 'මට යන්න ඕනේ කුමන ප්‍රාදේශීය ලේකම් කාර්යාලයටද?' },
    ],
  },
  ta: {
    label: 'தமிழ்',
    placeholder: 'சகாயவிடம் கேளுங்கள்…',
    quick: [
      { label: 'அடையாள அட்டை தொலைந்தது', text: 'என் தேசிய அடையாள அட்டை தொலைந்துவிட்டது. நான் என்ன செய்ய வேண்டும்?' },
      { label: 'கடவுச்சீட்டு', text: 'புதிய கடவுச்சீட்டுக்கு எப்படி விண்ணப்பிப்பது?' },
      { label: 'பிறப்புச் சான்றிதழ்', text: 'என் பிறப்புச் சான்றிதழின் நகலை எப்படி பெறுவது?' },
      { label: 'ஓட்டுநர் உரிமம்', text: 'ஓட்டுநர் உரிமத்தை எப்படி புதுப்பிப்பது?' },
      { label: 'என் அலுவலகம்', text: 'நான் எந்த பிரதேச செயலகத்திற்குச் செல்ல வேண்டும்?' },
    ],
  },
}

const GREETING = 'Hello! I’m Sahaya 👋\nI help you get ready for government services — what to bring, the fee, the form and where to go.\n\nAsk in English, සිංහල or தமிழ் — or Singlish and Tanglish.'

function timeLabel() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false })
}

function newMessage(id, direction, text, extra = {}) {
  return { id, direction, text, stamp: timeLabel(), ...extra }
}

function loadPanel() {
  try { return JSON.parse(sessionStorage.getItem(PANEL_KEY) || 'null') || {} } catch { return {} }
}

export default function AssistantPage({ callFirst }) {
  const [sessionId] = useState(getTabSession)
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [typing, setTyping] = useState(false)
  const [documentsOpen, setDocumentsOpen] = useState(false)
  const [language, setLanguage] = useState('en')
  const [panel, setPanel] = useState(loadPanel)          // { service, office, options } — the live checklist
  const [drawerOpen, setDrawerOpen] = useState(false)    // the checklist on narrow screens
  const [panelPulse, setPanelPulse] = useState(false)
  const nextId = useRef(1)
  const request = useRef(null)
  const chatRef = useRef(null)
  const draftRef = useRef(null)
  const startCallRef = useRef(null)
  const documentsButtonRef = useRef(null)
  const lang = LANGUAGES[language]

  const call = useBrowserCall((result) => {
    const message = newMessage(nextId.current++, 'out', '', { call: result })
    setMessages((previous) => [...previous, message])
    requestAnimationFrame(() => startCallRef.current?.focus())
  })
  const calling = Boolean(call.status)

  useEffect(() => () => request.current?.abort(), [])
  useEffect(() => {
    try { sessionStorage.setItem(PANEL_KEY, JSON.stringify(panel)) } catch { /* private mode */ }
  }, [panel])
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

  function applyDetails(details) {
    if (!details) return
    setPanel((previous) => {
      const next = { ...previous }
      if (details.service) { next.service = details.service; delete next.options }
      if (details.options) next.options = details.options
      if (details.office) next.office = details.office
      return next
    })
    setPanelPulse(true)
    setTimeout(() => setPanelPulse(false), 1600)
  }

  async function send(text, existingId) {
    const question = text.trim()
    if (!question || request.current) return
    setDrawerOpen(false)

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
      const { reply, details } = await sendChat(sessionId, question, controller.signal)
      applyDetails(details)
      const incoming = newMessage(nextId.current++, 'in', reply, { hasDetails: Boolean(details?.service || details?.office) })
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

  const checklistCount = panel.service?.documents?.length || 0
  const hasPanel = Boolean(panel.service || panel.office || panel.options?.length)

  return (
    <main className="sahaya-assistant" aria-label="Sahaya web assistant">
      <section className={`assistant-shell${drawerOpen ? ' drawer-open' : ''}`} aria-label="Chat and call Sahaya">
        <div className="conversation" inert={calling ? '' : undefined}>
          <header className="assistant-header">
            <a className="ib" href="/" aria-label="Back to Sahaya home"><AssistantIcon name="back" /></a>
            <img className="avatar" src={LOGO} alt="" />
            <div className="who">
              <h1>Sahaya</h1>
              <small><span className="online-dot" aria-hidden="true" />{typing ? 'Typing…' : 'Public services assistant'}</small>
            </div>
            <button type="button" className={`checklist-button${panelPulse ? ' pulse' : ''}`} onClick={() => setDrawerOpen(true)}
              aria-label={`Open checklist${hasPanel ? ' (updated)' : ''}`}>
              <PanelIcon name="list" /> <span>Checklist</span>
              {checklistCount > 0 && <em>{checklistCount}</em>}
            </button>
            <button className="call-button" ref={startCallRef} type="button" onClick={call.start} autoFocus={callFirst}>
              <AssistantIcon name="call" /> <span>Voice call</span>
            </button>
          </header>

          <div className="assistant-feed" ref={chatRef}>
            <div className="assistant-messages" role="log" aria-label="Conversation" aria-relevant="additions">
              <div className="msg in first greeting">
                {GREETING}
                <div className="lang-chips" role="group" aria-label="Choose your language">
                  {Object.entries(LANGUAGES).map(([code, entry]) => (
                    <button type="button" key={code} lang={code} aria-pressed={language === code}
                      className={language === code ? 'on' : ''} onClick={() => setLanguage(code)}>{entry.label}</button>
                  ))}
                </div>
              </div>
              <div className="quick-replies" role="group" aria-label="Common questions" lang={language}>
                {lang.quick.map(({ label, text }) => (
                  <button type="button" key={label} disabled={typing} onClick={() => send(text)}>{label}</button>
                ))}
              </div>
              {messages.map((message, index) => (
                <ChatMessage key={message.id} message={message} first={messages[index - 1]?.direction !== message.direction}
                  retry={() => send(message.question, message.retryId)} busy={typing}
                  onShowPanel={() => setDrawerOpen(true)} />
              ))}
              {typing && <div className="typing" aria-label="Sahaya is typing"><span /><span /><span /></div>}
            </div>
          </div>

          <div className="assistant-dock">
            <form className="assistant-composer" onSubmit={(event) => { event.preventDefault(); void send(draft) }}>
              <button className="vision-open" type="button" ref={documentsButtonRef} aria-haspopup="dialog"
                onClick={() => setDocumentsOpen(true)} title="Check documents or fill a form">
                <AssistantIcon name="document" /> <span>Documents</span>
              </button>
              <textarea ref={draftRef} rows="1" placeholder={lang.placeholder} aria-label="Message" maxLength="2000" value={draft}
                lang={language} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                    event.preventDefault()
                    void send(draft)
                  }
                }} />
              <button className="send-button" type="submit" aria-label="Send message" disabled={!draft.trim() || typing}>
                <AssistantIcon name="send" />
              </button>
            </form>
            <p className="assistant-note">Sahaya is an AI assistant. Confirm requirements with the responsible office before you visit.</p>
          </div>
        </div>

        <div className="panel-slot">
          <ServicePanel service={panel.service} office={panel.office} options={panel.options}
            examples={LANGUAGES.en.quick.slice(0, 3)} onAsk={(text) => send(text)}
            onClear={() => setPanel({})} onClose={() => setDrawerOpen(false)} />
        </div>
        {drawerOpen && <button type="button" className="drawer-scrim" aria-label="Close checklist" onClick={() => setDrawerOpen(false)} />}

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
