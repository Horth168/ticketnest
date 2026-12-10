// A holographic fan pass hanging on its lanyard from the top of the home page. It drops in when the page
// opens, swings and settles like a real one, turns toward the pointer so the foil catches the light, and can
// be grabbed and thrown. By default it is brand art (no real event, so it never
// goes out of date); with children it shows those instead, e.g. the buyer's own ticket.
import { useEffect, useRef } from 'react'
import { dateShort } from '../lib/format'

// the buyer's own ticket, for the pass (it = an order's item)
export function PassTicket({ it }) {
  return (
    <>
      <div className="fp-top"><b>{it.artist_name}</b></div>
      <p className="fp-title">{it.concert_title}</p>
      <div className="fp-foot"><span>{it.category_name} × {it.quantity}{it.concert_starts_at && <><br />{dateShort(it.concert_starts_at)}</>}</span><i /></div>
    </>
  )
}

// seconds: drop in and settle, then an idle sway that repeats without a seam
const INTRO = 12, LOOP = 21, SWAY = Math.PI * 2 / LOOP

export default function FanPass({ className = '', children }) {
  const box = useRef(null)
  const arm = useRef(null)
  const card = useRef(null)
  const foil = useRef(null)

  useEffect(() => {
    // the elements are kept here: React empties the refs when the page closes, a moment before this effect stops
    const el = arm.current, face = card.current, shine = foil.current, holder = box.current
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const looks = ([swing, turn, drop]) => [
      `translate3d(0, ${drop.toFixed(2)}px, 0) rotate(${swing.toFixed(3)}deg)`,
      `rotateY(${turn.toFixed(2)}deg) rotateX(${(Math.abs(turn) * -0.12).toFixed(2)}deg)`,
      `${(50 + turn * 1.5 + swing * 2).toFixed(1)}% 0`,
    ]
    const put = (p) => { [el.style.transform, face.style.transform, shine.style.backgroundPosition] = looks(p) }
    if (still) { put([3, -10, 0]); return undefined }

    // Swing, turn and drop are damped springs. The whole movement is worked out first and handed to the browser
    // as one animation, so it stays smooth while the page is still loading. Only a mouse or a grab needs live physics.
    let aim = 0, drag = null
    const advance = (p, dt) => {                     // p = [swing, turn, drop, their speeds, seconds]
      const s = p[6] += dt
      p[5] += (-70 * p[2] - 11 * p[5]) * dt; p[2] += p[5] * dt
      if (drag) p[3] = (drag.a - p[0]) * 12
      else p[3] += (-15 * (p[0] - Math.sin(s * SWAY * 3) * 2.4) - 1.1 * p[3]) * dt
      p[0] += p[3] * dt
      p[4] += (-26 * (p[1] - aim - Math.sin(s * SWAY * 2) * 13) - 4.2 * p[4] + p[3] * 0.5) * dt; p[1] += p[4] * dt
    }
    let p = [window.innerWidth < 640 ? 8 : 24, -150, -760, 0, 0, 0, 0]
    const path = [[...p]]
    for (let i = 1; i <= (INTRO + LOOP) * 120; i++) {
      advance(p, 1 / 120)
      if (i % (i <= 480 ? 2 : 12) === 0) path.push([...p])
    }
    const parts = [el, face, shine]
    const play = (from, to, options) => {
      const frames = path.filter((f) => f[6] > from - 0.001 && f[6] < to + 0.001)
      return parts.map((part, k) => part.animate(
        frames.map((f) => ({ offset: Math.min(1, Math.max(0, (f[6] - from) / (to - from))), [k === 2 ? 'backgroundPosition' : 'transform']: looks(f)[k] })),
        { duration: (to - from) * 1000, fill: 'both', ...options }))
    }
    let anims = play(0, INTRO, { delay: 300 }), looping = false
    anims[0].onfinish = () => { const intro = anims; anims = play(INTRO, INTRO + LOOP, { iterations: Infinity }); looping = true; intro.forEach((x) => x.cancel()) }

    let raf = 0, last = 0, visible = true
    const step = (t) => {
      if (!el.isConnected) return                   // page closed
      raf = requestAnimationFrame(step)
      const dt = Math.min(0.032, (t - last) / 1000 || 0.016)
      last = t
      if (!visible || document.hidden) return
      advance(p, dt); put(p)
    }
    const live = () => {                             // take over exactly where the animation is now
      if (raf) return
      const ms = anims[0].currentTime || 0
      const now = looping ? INTRO + (ms / 1000) % LOOP : Math.max(0, ms - 300) / 1000
      p = [...(path.find((f) => f[6] >= now) || path[path.length - 1])]
      put(p)
      anims[0].onfinish = null
      anims.forEach((x) => x.cancel())
      last = performance.now()
      raf = requestAnimationFrame(step)
    }
    const angle = (e) => {
      const b = holder.getBoundingClientRect()
      return Math.max(-55, Math.min(55, Math.atan2(b.left + b.width / 2 - e.clientX, Math.max(60, e.clientY - b.top)) * 57.3))
    }
    const move = (e) => {
      if (drag) { drag.a = angle(e); return }
      if (e.pointerType === 'mouse') { aim = (e.clientX / window.innerWidth - 0.6) * 46; live() }
    }
    const down = (e) => { e.preventDefault(); drag = { a: angle(e) }; live() }
    const up = () => { drag = null }
    window.addEventListener('pointermove', move, { passive: true })
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
    face.addEventListener('pointerdown', down)
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting })
    io.observe(holder.parentElement)
    return () => {
      anims[0].onfinish = null
      anims.forEach((x) => x.cancel())
      cancelAnimationFrame(raf); io.disconnect()
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up)
      face.removeEventListener('pointerdown', down)
    }
  }, [])

  return (
    <div ref={box} aria-hidden={!children} className={`fp ${className}`}>
      <div ref={arm} className="fp-arm">
        <div className="fp-strap" aria-hidden><span>TICKETNEST&nbsp;&nbsp;TICKETNEST&nbsp;&nbsp;TICKETNEST&nbsp;&nbsp;TICKETNEST</span></div>
        <div className="fp-clip" />
        <div ref={card} className="fp-card">
          <i className="fp-slot" />
          {children || (
            <>
              <div className="fp-top"><b>TicketNest</b><span>Fan pass</span></div>
              <p className="fp-big">See<br />them<br />live</p>
              <div className="fp-foot"><span>K-pop tickets,<br />fan to fan</span><i /></div>
            </>
          )}
          <div ref={foil} className="fp-foil" />
        </div>
      </div>
    </div>
  )
}
