import { useEffect, useRef, useState } from 'react'
import AssistantIcon from './AssistantIcon.jsx'
import { callDuration } from './useBrowserCall.js'

function CallTimer({ startedAt }) {
  const [duration, setDuration] = useState(() => callDuration(startedAt))

  useEffect(() => {
    const timer = setInterval(() => setDuration(callDuration(startedAt)), 500)
    return () => clearInterval(timer)
  }, [startedAt])

  return <span aria-hidden="true">{duration}</span>
}

export default function CallPanel({ call, logo }) {
  const endRef = useRef(null)
  useEffect(() => { endRef.current?.focus() }, [])

  return (
    <section id="call" role="dialog" aria-modal="true" aria-labelledby="callTitle" onKeyDown={(event) => {
      if (event.key === 'Escape') call.end()
    }}>
      <div className="enc" id="callTitle">Voice call</div>
      <h2>Sahaya</h2>
      <div className="st" role="status">{call.status}</div>
      {call.connectedAt && <div className="call-duration"><CallTimer startedAt={call.connectedAt} /></div>}
      <div className="ring" ref={call.ringRef}><img src={logo} alt="" /></div>
      {call.needsAudioTap && <button className="soundbtn" type="button" onClick={call.enableAudio}>Tap to hear Sahaya</button>}
      <p className="tip">
        Try asking what to do if you lost your NIC. Say “stop talking” to pause Sahaya and “Sahaya” to resume.
      </p>
      <div className="controls">
        <button className={`round${call.speakerMuted ? ' on' : ''}`} type="button" aria-label="Mute speaker" aria-pressed={call.speakerMuted} onClick={call.toggleSpeaker}>
          <AssistantIcon name="speaker" />
        </button>
        <button className={`round${call.microphoneMuted ? ' on' : ''}`} type="button" aria-label="Mute microphone" aria-pressed={call.microphoneMuted} onClick={call.toggleMicrophone}>
          <AssistantIcon name="microphone" />
        </button>
        <button className="round end" ref={endRef} type="button" aria-label="End call" onClick={call.end}>
          <AssistantIcon name="hangup" />
        </button>
      </div>
    </section>
  )
}
