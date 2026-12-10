import { useCallback, useEffect, useRef, useState } from 'react'
import Lenis from 'lenis'
import 'lenis/dist/lenis.css'
import ChatPrompt from './ChatPrompt.jsx'
import GateIntro from './GateIntro.jsx'
import Home from './Home.jsx'
import WhatsAppFab from './WhatsAppFab.jsx'

const INTRO_SEEN_KEY = 'sahaya:intro-seen'
const CHAT_PROMPT_DISMISSED_KEY = 'sahaya:chat-prompt-dismissed-until'
const CHAT_PROMPT_COOLDOWN_MS = 48 * 60 * 60 * 1000

function canShowChatPrompt() {
  try {
    const dismissedUntil = Number(localStorage.getItem(CHAT_PROMPT_DISMISSED_KEY)) || 0
    return Date.now() >= dismissedUntil
  } catch {
    return true
  }
}

function hasSeenIntro() {
  try {
    return sessionStorage.getItem(INTRO_SEEN_KEY) === 'true'
  } catch {
    return false
  }
}

function rememberIntro() {
  try {
    sessionStorage.setItem(INTRO_SEEN_KEY, 'true')
  } catch {
    // The intro still works when the browser blocks storage.
  }
}

export default function App() {
  const homeRef = useRef(null)
  const [entered, setEntered] = useState(hasSeenIntro)
  const [showChatPrompt, setShowChatPrompt] = useState(canShowChatPrompt)

  function dismissChatPrompt() {
    try {
      localStorage.setItem(CHAT_PROMPT_DISMISSED_KEY, String(Date.now() + CHAT_PROMPT_COOLDOWN_MS))
    } catch {
      // Dismissal still works on the current page when storage is blocked.
    }
    setShowChatPrompt(false)
  }

  // Start at the top on each visit.
  useEffect(() => {
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual'
    window.scrollTo(0, 0)
  }, [])

  const onEnter = useCallback(() => {
    rememberIntro()
    document.body.classList.remove('intro-lock')
    window.scrollTo(0, 0)
    setShowChatPrompt(canShowChatPrompt())
    setEntered(true)                     // the gate unmounts and never comes back
  }, [])

  // smooth scrolling for the homepage, only after the viewer has crossed the threshold
  useEffect(() => {
    if (!entered) return
    document.body.classList.remove('intro-lock')
    const lenis = new Lenis({ lerp: 0.085, wheelMultiplier: 0.9, touchMultiplier: 1.4, smoothWheel: true })
    let raf = requestAnimationFrame(function loop(t) { lenis.raf(t); raf = requestAnimationFrame(loop) })
    const onClick = (e) => {
      const a = e.target.closest('a[href^="#"]')
      if (!a) return
      const el = document.querySelector(a.getAttribute('href'))
      if (!el) return
      e.preventDefault()
      lenis.scrollTo(el, { offset: -76, duration: 1.2 })
    }
    document.addEventListener('click', onClick)
    return () => { cancelAnimationFrame(raf); document.removeEventListener('click', onClick); lenis.destroy() }
  }, [entered])

  return (
    <>
      <Home homeRef={homeRef} entered={entered} />
      {!entered && <GateIntro homeRef={homeRef} onReady={rememberIntro} onEnter={onEnter} onChatSelect={dismissChatPrompt} />}
      {entered && showChatPrompt && <ChatPrompt onDismiss={dismissChatPrompt} />}
      {entered && <WhatsAppFab />}
    </>
  )
}
