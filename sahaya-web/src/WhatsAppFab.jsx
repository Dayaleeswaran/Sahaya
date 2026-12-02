// Floating "chat on WhatsApp" button: opens the Sahaya WhatsApp channel preview (sahaya-voice/whatsapp_server.py).
const SIMULATOR_URL = import.meta.env.VITE_SIMULATOR_URL || 'http://localhost:7861/simulator'

export default function WhatsAppFab() {
  return (
    <a className="wa-fab" href={SIMULATOR_URL} target="_blank" rel="noopener noreferrer"
       aria-label="Chat or call Sahaya on WhatsApp (opens in a new tab)">
      <span className="wa-fab-label">Chat with Sahaya</span>
      <span className="wa-fab-icon" aria-hidden="true">
        <svg viewBox="0 0 32 32">
          <path className="wa-fab-ring" d="M16 3.5A12.5 12.5 0 0 0 5.2 22.3L3.6 28.4l6.3-1.6A12.5 12.5 0 1 0 16 3.5z" />
          <path className="wa-fab-phone" d="M11.6 9.6c.3 0 .6 0 .8.6l1 2.4c.1.3 0 .6-.1.8l-.7.9c-.2.2-.2.5 0 .8a9.6 9.6 0 0 0 4.4 3.8c.3.1.6.1.8-.1l.9-1.1c.2-.3.5-.3.8-.2l2.4 1.1c.3.1.5.3.5.6 0 .7-.2 1.6-.8 2.1-.7.6-1.8.9-3 .6a14 14 0 0 1-8.4-7.5c-.6-1.2-.5-2.6.1-3.4.4-.6.9-.9 1.3-.9z" />
        </svg>
      </span>
    </a>
  )
}
