import { useEffect, useRef, useState } from 'react'
import ChatLinks from './ChatLinks.jsx'

const N = 377                    // frames in /public/frames (48 fps, motion-interpolated)
const LAST = N - 1
const FW = 1600, FH = 900        // frame size
const FRAMES_PER_NOTCH = 22      // one mouse-wheel notch (100px) moves the camera this many frames
const MAX_SPEED = 170            // frames per second at most
const MAX_LEAD = 26              // how far ahead of the camera input may queue (stops soon after you stop)
const SMOOTH_TIME = 0.14         // easing into each new target (s)
const KEY_FRAMES = 40            // ↓ / Space / PageDown / button press
const AHEAD = 80, BEHIND = 2     // decoded-frame window around the camera
const MAX_DECODES = 5

const src = (i) => `/frames/f${String(i).padStart(3, '0')}.webp`

/** Critically damped spring with a speed limit (no overshoot). Returns [value, velocity]. */
function smoothDamp(current, target, velocity, smoothTime, maxSpeed, dt) {
  const omega = 2 / smoothTime
  const x = omega * dt
  const exp = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x)
  const maxChange = maxSpeed * smoothTime
  const change = Math.max(-maxChange, Math.min(maxChange, current - target))
  const t2 = current - change
  const temp = (velocity + omega * change) * dt
  let v = (velocity - omega * temp) * exp
  let out = t2 + (change + temp) * exp
  if ((target - current > 0) === (out > target)) { out = target; v = 0 }   // never pass the target
  return [out, v]
}

/**
 * One-way, scroll-controlled entrance.
 * Nothing moves until the viewer scrolls, swipes or presses a key/the button,
 * and it stops as soon as they stop. Scrolling back up is ignored.
 */
export default function GateIntro({ homeRef, onReady, onEnter, onChatSelect }) {
  const canvasRef = useRef(null)
  const barRef = useRef(null)
  const btnRef = useRef(null)
  const rootRef = useRef(null)
  const loaderRef = useRef(null)
  const pctRef = useRef(null)
  const skipRef = useRef(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d', { alpha: true })
    let alive = true
    let target = 0, current = 0, velocity = 0, carry = 0      // all in frames
    let drawn = -1, raf = 0, last = 0, finished = false
    let loaded = 0, gateOpen = false, enterTimer = 0
    const downloads = new AbortController()

    // ── frames: download every file (small, compressed); keep only a short window decoded ──
    const blobs = new Array(N)
    const bitmaps = new Map()                 // index -> ImageBitmap
    const decoding = new Set()
    async function fetchFrame(i) {
      try {
        const response = await fetch(src(i), { signal: downloads.signal })
        const type = response.headers.get('content-type')?.split(';')[0]
        if (!response.ok || !['image/webp', 'application/octet-stream'].includes(type)) return
        const blob = await response.blob()
        if (!alive || finished || !blob.size) return
        blobs[i] = blob
        loaded++
        setLoader(loaded / N)
      } catch { /* a failed download can be retried after the current attempt */ }
    }

    function setLoader(p) {
      loaderRef.current?.style.setProperty('--p', p.toFixed(3))
      if (pctRef.current) pctRef.current.textContent = `${Math.floor(p * 100)}%`
    }
    function openGate() {
      gateOpen = true
      loaderRef.current?.classList.add('out')
      rootRef.current?.classList.add('open')
      draw(true)
      onReady()
    }
    async function decode(i) {
      decoding.add(i)
      try {
        const bmp = await createImageBitmap(blobs[i])
        const base = Math.floor(current)
        if (!alive || finished || i < base - BEHIND || i > base + AHEAD) { bmp.close(); return }
        bitmaps.set(i, bmp)
        if (Math.abs(i - current) < 2) draw(true)
      } catch {
        // Avoid repeatedly decoding a broken frame. The canvas keeps its last valid frame.
        blobs[i] = undefined
      } finally { decoding.delete(i); pump() }
    }
    function pump() {
      if (!alive || finished) return
      const base = Math.floor(current)
      for (const [i, bmp] of bitmaps) if (i < base - BEHIND || i > base + AHEAD) { bmp.close(); bitmaps.delete(i) }
      const stride = Math.abs(velocity) > 90 ? 2 : 1          // at speed every other frame is enough
      for (let pass = 0; pass < stride; pass++) {
        for (let i = base + pass; i <= Math.min(LAST, base + AHEAD) && decoding.size < MAX_DECODES; i += stride) {
          if (blobs[i] && !bitmaps.has(i) && !decoding.has(i)) decode(i)
        }
      }
    }
    async function loadIntro() {
      setLoader(0)
      await fetchFrame(0)
      if (!alive || finished) return
      if (!blobs[0]) {
        setLoadFailed(true)
        return
      }
      const firstFrame = await createImageBitmap(blobs[0])
      if (!alive || finished) {
        firstFrame.close()
        return
      }
      bitmaps.set(0, firstFrame)
      rootRef.current?.classList.add('ready')
      draw(true)
      let next = 1
      const worker = async () => {
        while (alive && !finished && next < N) {
          const i = next++
          await fetchFrame(i)
          if (i <= AHEAD) pump()
        }
      }
      await Promise.all(Array.from({ length: 6 }, worker))
      if (!alive || finished) return
      if (loaded !== N) {
        setLoadFailed(true)
        return
      }
      pump()
      openGate()
    }
    void loadIntro().catch(() => {
      if (alive && !finished) setLoadFailed(true)
    })

    // ── canvas: never larger than the frames themselves need ──
    function fit() {
      const dpr = window.devicePixelRatio || 1
      const need = Math.max(FW / innerWidth, FH / innerHeight, 1)   // beyond this the frame is only upscaled
      const k = Math.min(dpr, need)
      canvas.width = Math.round(innerWidth * k)
      canvas.height = Math.round(innerHeight * k)
      ctx.imageSmoothingEnabled = true
      ctx.imageSmoothingQuality = 'medium'
      draw(true)
      placeButton()
    }
    // keep the button just under the logo's subtitle, wherever the cover-fit puts it
    const SUBTITLE_BOTTOM = 0.845                          // subtitle bottom, as a fraction of frame height
    function placeButton() {
      const btn = btnRef.current
      if (!btn) return
      const s = Math.max(innerWidth / FW, innerHeight / FH)
      const dh = FH * s, dy = (innerHeight - dh) / 2
      const below = dy + SUBTITLE_BOTTOM * dh + 14
      const h = btn.offsetHeight
      btn.style.top = `${Math.max(0, Math.min(below, innerHeight - h - 10))}px`
      btn.style.bottom = 'auto'
      btn.classList.toggle('tight', below + h > innerHeight - 10)
    }
    function frameAt(i) {                               // exact frame, else the closest decoded one before it
      for (let k = i; k >= Math.max(0, i - 8); k--) if (bitmaps.has(k)) return bitmaps.get(k)
      return null
    }
    function draw(force) {
      const pos = current
      if (!force && Math.abs(pos - drawn) < 0.004) return
      const k = Math.floor(pos), f = pos - k
      const a = frameAt(k)
      if (!a) return
      const cw = canvas.width, ch = canvas.height
      const s = Math.max(cw / FW, ch / FH)                 // cover
      const dw = FW * s, dh = FH * s, dx = (cw - dw) / 2, dy = (ch - dh) / 2
      ctx.clearRect(0, 0, cw, ch)
      ctx.globalAlpha = 1
      ctx.drawImage(a, dx, dy, dw, dh)
      // cross-fade toward the next frame while moving slowly; when fast, one frame per refresh is already fluid
      const b = bitmaps.get(k + 1)
      const w = Math.max(0, Math.min(1, (110 - Math.abs(velocity)) / 60))   // fades smoothly, no pop
      if (b && f * w > 0.01) { ctx.globalAlpha = f * w; ctx.drawImage(b, dx, dy, dw, dh); ctx.globalAlpha = 1 }
      drawn = pos
    }

    // ── the loop only runs while there is somewhere to go ──
    function render() {
      draw(false)
      const p = current / LAST
      barRef.current.style.transform = `scaleX(${p})`
      btnRef.current.classList.toggle('hide', current > 1.5)
    }
    function tick(now) {
      const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
      last = now
      ;[current, velocity] = smoothDamp(current, target, velocity, SMOOTH_TIME, MAX_SPEED, dt)
      if (Math.abs(target - current) < 0.02) { current = target; velocity = 0 }   // land cleanly
      render()
      pump()
      if (current === LAST) {
        if (blobs[LAST] && !bitmaps.has(LAST)) {
          raf = requestAnimationFrame(tick)
          return
        }
        draw(true)
        return finish()
      }
      if (current === target) { draw(true); raf = 0; return }   // settled exactly on a whole frame: crisp
      raf = requestAnimationFrame(tick)
    }
    function kick() { if (!raf && !finished) { last = performance.now(); raf = requestAnimationFrame(tick) } }
    function advance(frames) {
      if (finished || !gateOpen || !(frames > 0)) return    // one way only: up/back is ignored
      carry += frames
      const whole = Math.floor(carry)                       // targets are always whole frames
      if (!whole) return
      carry -= whole
      target = Math.min(LAST, target + whole, Math.ceil(current) + MAX_LEAD)
      kick()
    }

    // ── manual input only ──
    function onWheel(e) {
      e.preventDefault()
      let d = e.deltaY
      if (e.deltaMode === 1) d *= 33
      else if (e.deltaMode === 2) d *= innerHeight
      advance(Math.min(d, 120) / 100 * FRAMES_PER_NOTCH)
    }
    let ty = null
    const onTouchStart = (e) => { ty = e.touches[0].clientY }
    function onTouchMove(e) {
      e.preventDefault()
      if (ty === null) return
      const y = e.touches[0].clientY
      advance((ty - y) / innerHeight * 210)
      ty = y
    }
    const onTouchEnd = () => { ty = null }
    function onKey(e) {
      const space = e.key === ' ' || e.key === 'Spacebar'
      if (space && e.target instanceof Element && e.target.closest('button, a, input, select, textarea')) return
      if (['ArrowDown', 'PageDown', ' ', 'Spacebar'].includes(e.key)) { e.preventDefault(); advance(KEY_FRAMES) }
    }
    const onBtn = () => advance(KEY_FRAMES)
    function finish() {
      if (finished) return
      finished = true
      downloads.abort()
      cancelAnimationFrame(raf)
      raf = 0
      cleanup()
      for (const b of bitmaps.values()) b.close()
      bitmaps.clear()
      rootRef.current?.classList.add('done')               // fade the gate away …
      enterTimer = setTimeout(onEnter, 450)                 // … then remove it for good
    }
    function cleanup() {
      removeEventListener('wheel', onWheel)
      removeEventListener('touchstart', onTouchStart)
      removeEventListener('touchmove', onTouchMove)
      removeEventListener('touchend', onTouchEnd)
      removeEventListener('keydown', onKey)
      removeEventListener('resize', fit)
      btnRef.current?.removeEventListener('click', onBtn)
      skipRef.current?.removeEventListener('click', finish)
    }

    addEventListener('wheel', onWheel, { passive: false })
    addEventListener('touchstart', onTouchStart, { passive: true })
    addEventListener('touchmove', onTouchMove, { passive: false })
    addEventListener('touchend', onTouchEnd)
    addEventListener('keydown', onKey)
    addEventListener('resize', fit)
    btnRef.current.addEventListener('click', onBtn)
    skipRef.current.addEventListener('click', finish)
    fit()
    render()

    return () => {
      alive = false
      downloads.abort()
      clearTimeout(enterTimer)
      cancelAnimationFrame(raf)
      cleanup()
      for (const b of bitmaps.values()) b.close()
      bitmaps.clear()
    }
  }, [attempt, homeRef, onReady, onEnter])

  return (
    <div id="intro" ref={rootRef} role="dialog" aria-label="Sahaya entrance">
      <canvas id="gate" ref={canvasRef} aria-hidden="true" />
      <button className="enter" ref={btnRef} type="button">
        <span className="mouse" aria-hidden="true" />
        <span>Scroll to enter<small>use your mouse wheel or swipe up</small></span>
      </button>
      <div className="bar" ref={barRef} />
      <div className="intro-actions">
        <nav className="intro-chat-links" aria-label="Chat with Sahaya"><ChatLinks onSelect={onChatSelect} /></nav>
        <button type="button" className="intro-skip" ref={skipRef}>Skip intro</button>
      </div>

      <div className="loader" ref={loaderRef} role="status" aria-live="polite" aria-label="Loading the Sahaya entrance">
        <div className="loader-mark" aria-hidden="true">
          <svg viewBox="0 0 120 150">
            <path className="arch-track" d="M16 144V64a44 44 0 0 1 88 0v80" />
            <path className="arch-fill" pathLength="1" d="M16 144V64a44 44 0 0 1 88 0v80" />
            <path className="arch-step" d="M6 146h108" />
          </svg>
          <img src="/img/sahaya-logo.webp" alt="" />
        </div>
        <p className="loader-pct" ref={pctRef}>0%</p>
        <p className="loader-caption">
          <span lang="en">Opening the gate…</span>
          <span lang="si">දොරටුව විවෘත වෙමින්…</span>
          <span lang="ta">வாயில் திறக்கிறது…</span>
        </p>
        {loadFailed && (
          <>
            <p>Some intro frames couldn’t load.</p>
            <button type="button" className="intro-retry" onClick={() => {
              setLoadFailed(false)
              setAttempt(value => value + 1)
            }}>Retry loading</button>
          </>
        )}
      </div>
    </div>
  )
}
