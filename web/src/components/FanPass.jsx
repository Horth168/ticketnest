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

export default function FanPass({ className = '', children }) {
  const box = useRef(null)
  const arm = useRef(null)
  const card = useRef(null)

  useEffect(() => {
    const el = arm.current, face = card.current
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const put = (swing, turn, drop) => {
      el.style.transform = `translate3d(0, ${drop.toFixed(1)}px, 0) rotate(${swing.toFixed(2)}deg)`
      face.style.transform = `rotateY(${turn.toFixed(2)}deg) rotateX(${(Math.abs(turn) * -0.12).toFixed(2)}deg)`
      face.style.setProperty('--f', (50 + turn * 1.5 + swing * 2).toFixed(1) + '%')
    }
    if (still) { put(3, -10, 0); return undefined }

    let a = 24, va = 0, r = -150, vr = 0, y = -760, vy = 0      // swing, turn, drop (each a damped spring)
    let aim = 0, drag = null, raf = 0, last = 0, t0 = 0, visible = true
    put(a, r, y)
    const step = (t) => {
      raf = requestAnimationFrame(step)
      if (!t0) t0 = t
      const dt = Math.min(0.032, (t - last) / 1000 || 0.016)
      last = t
      if (!visible || document.hidden || t - t0 < 350) return
      const s = t / 1000
      vy += (-70 * y - 11 * vy) * dt; y += vy * dt
      if (drag) { const want = drag.a; va = (want - a) * 12; a += va * dt }
      else { va += (-15 * (a - Math.sin(s * 0.9) * 2.4) - 1.1 * va) * dt; a += va * dt }
      vr += (-26 * (r - aim - Math.sin(s * 0.6) * 13) - 4.2 * vr + va * 0.5) * dt; r += vr * dt
      put(a, r, y)
    }
    const angle = (e) => {
      const b = box.current.getBoundingClientRect()
      return Math.max(-55, Math.min(55, Math.atan2(b.left + b.width / 2 - e.clientX, Math.max(60, e.clientY - b.top)) * 57.3))
    }
    const move = (e) => {
      if (drag) { drag.a = angle(e); return }
      if (e.pointerType === 'mouse') aim = (e.clientX / window.innerWidth - 0.6) * 46
    }
    const down = (e) => { e.preventDefault(); drag = { a: angle(e) } }
    const up = () => { drag = null }
    raf = requestAnimationFrame(step)
    window.addEventListener('pointermove', move, { passive: true })
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
    face.addEventListener('pointerdown', down)
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting })
    io.observe(box.current.parentElement)
    return () => {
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
          <div className="fp-foil" />
        </div>
      </div>
    </div>
  )
}
