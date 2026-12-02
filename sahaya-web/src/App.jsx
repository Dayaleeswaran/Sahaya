import { useCallback, useEffect, useRef, useState } from 'react'
import Lenis from 'lenis'
import 'lenis/dist/lenis.css'
import GateIntro from './GateIntro.jsx'
import Home from './Home.jsx'
import WhatsAppFab from './WhatsAppFab.jsx'

export default function App() {
  const homeRef = useRef(null)
  const [entered, setEntered] = useState(false)

  // always begin at the very first frame, at the top, with the page locked
  useEffect(() => {
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual'
    window.scrollTo(0, 0)
  }, [])

  const onEnter = useCallback(() => {
    document.body.classList.remove('intro-lock')
    window.scrollTo(0, 0)
    setEntered(true)                     // the gate unmounts and never comes back
  }, [])

  // smooth scrolling for the homepage, only after the viewer has crossed the threshold
  useEffect(() => {
    if (!entered) return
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
      {!entered && <GateIntro homeRef={homeRef} onEnter={onEnter} />}
      {entered && <WhatsAppFab />}
    </>
  )
}
