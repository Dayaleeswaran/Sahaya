import { useEffect, useRef, useState } from 'react'
import { closePeer, exchangeOffer, getIceServers } from './api.js'

const MICROPHONE = { echoCancellation: true, noiseSuppression: true, autoGainControl: true }

export function callDuration(startedAt) {
  const seconds = Math.floor((Date.now() - startedAt) / 1000)
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}

function waitForIce(peer) {
  if (peer.iceGatheringState === 'complete') return Promise.resolve()

  return new Promise((resolve) => {
    const done = () => {
      clearTimeout(timeout)
      peer.removeEventListener('icegatheringstatechange', onStateChange)
      resolve()
    }
    const onStateChange = () => {
      if (peer.iceGatheringState === 'complete') done()
    }
    const timeout = setTimeout(done, 3000)
    peer.addEventListener('icegatheringstatechange', onStateChange)
  })
}

function stopTracks(stream) {
  stream?.getTracks().forEach((track) => track.stop())
}

function dispose(call) {
  if (!call) return

  clearTimeout(call.connectTimeout)
  clearInterval(call.meter)

  if (call.peer) {
    call.peer.ontrack = null
    call.peer.onconnectionstatechange = null
    call.peer.close()
  }
  stopTracks(call.microphone)
  call.audio.pause()
  call.audio.srcObject = null
  if (call.audioContext) void call.audioContext.close().catch(() => {})
  closePeer(call.peerId)
}

export default function useBrowserCall(onCallEnded) {
  const current = useRef(null)
  const audioRef = useRef(null)
  const ringRef = useRef(null)
  const [status, setStatus] = useState(null)
  const [connectedAt, setConnectedAt] = useState(null)
  const [microphoneMuted, setMicrophoneMuted] = useState(false)
  const [speakerMuted, setSpeakerMuted] = useState(false)
  const [needsAudioTap, setNeedsAudioTap] = useState(false)

  useEffect(() => () => {
    const call = current.current
    current.current = null
    dispose(call)
  }, [])

  function finish(call, reason, failed = false) {
    if (current.current !== call) return

    current.current = null
    dispose(call)
    setStatus(null)
    setConnectedAt(null)
    onCallEnded({ reason, failed, duration: call.startedAt ? callDuration(call.startedAt) : null })
  }

  async function playAudio(call) {
    if (call.audioContext) void call.audioContext.resume().catch(() => {})
    try {
      await call.audio.play()
      if (current.current === call) setNeedsAudioTap(false)
    } catch {
      if (current.current === call) setNeedsAudioTap(true)
    }
  }

  function showRemoteAudio(call, track) {
    const stream = new MediaStream([track])
    call.audio.srcObject = stream
    void playAudio(call)

    if (!call.audioContext || call.meter) return
    const analyser = call.audioContext.createAnalyser()
    call.audioContext.createMediaStreamSource(stream).connect(analyser)
    analyser.fftSize = 256
    const levels = new Uint8Array(analyser.frequencyBinCount)
    call.meter = setInterval(() => {
      if (!ringRef.current) return
      analyser.getByteFrequencyData(levels)
      const level = Math.min(1, levels.reduce((sum, value) => sum + value, 0) / levels.length / 60)
      ringRef.current.style.setProperty('--voice-level', `${Math.round(level * 30)}px`)
    }, 80)
  }

  async function start() {
    if (current.current) return

    if (!navigator.mediaDevices?.getUserMedia || !window.RTCPeerConnection) {
      onCallEnded({ reason: 'Calls need a supported browser on HTTPS or localhost.', failed: true })
      return
    }

    const call = { audio: audioRef.current }
    current.current = call
    call.audio.muted = false
    setStatus('Calling…')
    setMicrophoneMuted(false)
    setSpeakerMuted(false)
    setNeedsAudioTap(false)

    // Begin unlocking playback while the call button's activation is still available.
    if (window.AudioContext) {
      call.audioContext = new AudioContext()
      void call.audioContext.resume().catch(() => {})
    }
    void call.audio.play().catch(() => {})

    try {
      const microphone = await navigator.mediaDevices.getUserMedia({ audio: MICROPHONE })
      if (current.current !== call) {
        stopTracks(microphone)
        return
      }
      call.microphone = microphone
    } catch (error) {
      const reason = error.name === 'NotFoundError' ? 'No microphone found' : 'Microphone unavailable. Check permission and try again.'
      finish(call, reason, true)
      return
    }

    try {
      const iceServers = await getIceServers(AbortSignal.timeout(5_000))
      if (current.current !== call) return
      const peer = new RTCPeerConnection({ iceServers })
      call.peer = peer
      call.connectTimeout = setTimeout(() => finish(call, 'Call connection timed out', true), 35_000)

      peer.addTransceiver(call.microphone.getAudioTracks()[0], {
        direction: 'sendrecv',
        streams: [call.microphone],
      })
      peer.ontrack = ({ track }) => {
        if (current.current === call && track.kind === 'audio') showRemoteAudio(call, track)
      }
      peer.onconnectionstatechange = () => {
        if (current.current !== call) return

        if (peer.connectionState === 'connected' && !call.startedAt) {
          clearTimeout(call.connectTimeout)
          call.startedAt = Date.now()
          setConnectedAt(call.startedAt)
          setStatus('Connected')
        } else if (['closed', 'disconnected', 'failed'].includes(peer.connectionState)) {
          finish(call, call.startedAt ? 'Call dropped' : 'Couldn’t connect', true)
        }
      }

      await peer.setLocalDescription(await peer.createOffer())
      await waitForIce(peer)
      if (current.current !== call) return

      // Let an in-flight offer return its peer ID so a call canceled during setup can close the remote peer.
      const answer = await exchangeOffer(peer.localDescription, AbortSignal.timeout(30_000))
      if (current.current !== call) {
        closePeer(answer.pc_id)
        return
      }
      call.peerId = answer.pc_id
      setStatus('Ringing…')
      await peer.setRemoteDescription({ sdp: answer.sdp, type: answer.type })
    } catch {
      finish(call, 'Couldn’t connect. Try calling again.', true)
    }
  }

  function end() {
    if (current.current) finish(current.current, 'Cancelled')
  }

  function toggleMicrophone() {
    const microphone = current.current?.microphone
    if (!microphone) return

    const muted = microphone.getAudioTracks().some((track) => track.enabled)
    microphone.getAudioTracks().forEach((track) => { track.enabled = !muted })
    setMicrophoneMuted(muted)
  }

  function toggleSpeaker() {
    const audio = current.current?.audio
    if (!audio) return

    audio.muted = !audio.muted
    setSpeakerMuted(audio.muted)
  }

  function enableAudio() {
    if (current.current) void playAudio(current.current)
  }

  return {
    status, connectedAt, microphoneMuted, speakerMuted, needsAudioTap, audioRef, ringRef,
    start, end, toggleMicrophone, toggleSpeaker, enableAudio,
  }
}
