const telegramHandle = 'Sahaya_lk'

export default function ChatLinks({ onSelect }) {
  return (
    <>
      <a className="btn btn-ghost" href="/assistant" onClick={onSelect}>Live chat</a>
      <a className="btn btn-telegram" href={`https://t.me/${telegramHandle}`} onClick={onSelect}>
        Telegram <span className="telegram-handle">@{telegramHandle}</span>
      </a>
    </>
  )
}
