import AssistantIcon from './AssistantIcon.jsx'

const INLINE_TOKEN = /(\[([^\]\n]+)\]\((https?:\/\/(?:[^()\s]+|\([^()\s]*\))+)\)|https?:\/\/[^\s<>"\]\[]+|\*\*([^*\n]+)\*\*|\*([^*\n]+)\*|_([^_\n]+)_)/gi

function ReplyText({ text }) {
  const parts = []
  let position = 0

  for (const match of text.matchAll(INLINE_TOKEN)) {
    const [token, , label, destination, strong, bold, italic] = match
    parts.push(text.slice(position, match.index))

    if (destination) {
      parts.push(<a key={match.index} href={destination} target="_blank" rel="noopener noreferrer">{label}</a>)
    } else if (/^https?:\/\//i.test(token)) {
      const url = token.replace(/[.,;:!?]+$/, '')
      parts.push(<a key={match.index} href={url} target="_blank" rel="noopener noreferrer">{url}</a>)
      parts.push(token.slice(url.length))
    } else if (strong || bold) {
      parts.push(<strong key={match.index}>{strong || bold}</strong>)
    } else {
      parts.push(<em key={match.index}>{italic}</em>)
    }
    position = match.index + token.length
  }

  parts.push(text.slice(position))
  return parts
}

export default function ChatMessage({ message, first, retry, busy, onShowPanel }) {
  const { direction, text, stamp, sent, call, error, hasDetails } = message

  return (
    <div className={`msg ${direction}${first ? ' first' : ''}`}>
      {call ? (
        <div className={`callcard${call.failed ? ' missed' : ''}`}>
          <span className="ci"><AssistantIcon name="call" /></span>
          <span><b>Voice call</b><span className="call-result">{call.failed || !call.duration ? call.reason : call.duration}</span></span>
        </div>
      ) : direction === 'in' ? <ReplyText text={text} /> : text}
      {hasDetails && onShowPanel && (
        <button className="show-panel" type="button" onClick={onShowPanel}>View checklist →</button>
      )}
      {error && <button className="retry" type="button" onClick={retry} disabled={busy}>Retry</button>}
      <span className="meta" aria-hidden="true">
        {stamp}
        {direction === 'out' && !call && <AssistantIcon name="read" className={`tick${sent ? ' read' : ''}`} />}
      </span>
    </div>
  )
}
