import { useEffect, useRef } from 'react'
import ChatLinks from './ChatLinks.jsx'

export default function ChatPrompt({ onDismiss }) {
  const dialogRef = useRef(null)

  useEffect(() => {
    const dialog = dialogRef.current
    dialog.showModal()
    return () => dialog.close()
  }, [])

  return (
    <dialog className="chat-prompt" aria-labelledby="chat-prompt-title" data-lenis-prevent="" ref={dialogRef}
      onCancel={(event) => {
        event.preventDefault()
        onDismiss()
      }}>
      <h2 id="chat-prompt-title">Chat with Sahaya</h2>
      <div className="chat-prompt-links">
        <ChatLinks onSelect={onDismiss} />
        <a className="btn btn-primary" href="/assistant?mode=call" onClick={onDismiss}>Start a voice call</a>
      </div>
      <button className="btn btn-ghost chat-prompt-close" type="button" onClick={onDismiss}>Close</button>
    </dialog>
  )
}
