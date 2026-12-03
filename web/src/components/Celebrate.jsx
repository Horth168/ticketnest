// Payment confirmed: a check draws itself, confetti falls and the ticket slides out like it is being printed.
// Shown once per order. With "reduce motion" on, the card simply fades in (no confetti, no movement).
import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { useT } from '../i18n'
import { cls } from '../lib/format'
import { ShowDate } from './ui'

const COLORS = ['#8B5CF6', '#EC4899', '#F59E0B', '#22D3EE', '#34D399', '#F472B6', '#FFFFFF']
export const reducedMotion = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

function Confetti() {
  const ref = useRef(null)
  useEffect(() => {
    const cv = ref.current
    if (!cv || reducedMotion()) return
    const dpr = Math.min(2, window.devicePixelRatio || 1)
    const W = window.innerWidth, H = window.innerHeight
    cv.width = W * dpr; cv.height = H * dpr
    const g = cv.getContext('2d')
    g.scale(dpr, dpr)
    // two bursts from the lower corners plus a soft rain from the top
    const parts = []
    const add = (x, y, vx, vy) => parts.push({
      x, y, vx, vy, r: Math.random() * Math.PI, vr: (Math.random() - 0.5) * 0.3,
      w: 6 + Math.random() * 6, h: 8 + Math.random() * 8, c: COLORS[(Math.random() * COLORS.length) | 0],
      shape: Math.random() < 0.25 ? 'circle' : 'rect',
    })
    for (let i = 0; i < 70; i++) add(0, H * 0.75, 4 + Math.random() * 9, -(10 + Math.random() * 10))
    for (let i = 0; i < 70; i++) add(W, H * 0.75, -(4 + Math.random() * 9), -(10 + Math.random() * 10))
    for (let i = 0; i < 50; i++) add(Math.random() * W, -20 - Math.random() * 200, (Math.random() - 0.5) * 2, 2 + Math.random() * 3)
    let raf = 0
    const start = performance.now()
    let last = start
    const frame = (now) => {
      const t = now - start
      // same speed on 60 Hz and 120 Hz+ screens: physics is scaled to a 60 fps frame
      const k = Math.min(3, Math.max(0.2, (now - last) / 16.67))
      last = now
      g.clearRect(0, 0, W, H)
      for (const p of parts) {
        const drag = Math.pow(0.985, k)
        p.vy += 0.3 * k; p.vx *= drag; p.vy *= drag
        if (p.vy > 4) p.vy = 4 + (p.vy - 4) * 0.9     // flutter down slowly like paper
        p.x += p.vx * k + Math.sin((t + p.r * 300) / 260) * 0.6 * k; p.y += p.vy * k; p.r += p.vr * k
        g.save()
        g.globalAlpha = Math.max(0, Math.min(1, (3600 - t) / 800))
        g.translate(p.x, p.y); g.rotate(p.r)
        g.fillStyle = p.c
        if (p.shape === 'circle') { g.beginPath(); g.arc(0, 0, p.w / 2.4, 0, Math.PI * 2); g.fill() }
        else g.fillRect(-p.w / 2, -p.h / 2 * Math.abs(Math.cos(p.r * 2)), p.w, p.h * Math.abs(Math.cos(p.r * 2)) + 1)
        g.restore()
      }
      if (t < 3600) raf = requestAnimationFrame(frame)
      else g.clearRect(0, 0, W, H)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [])
  return <canvas ref={ref} className="pointer-events-none fixed inset-0 h-full w-full" aria-hidden="true" />
}

export default function Celebrate({ o, onClose }) {
  const { t } = useT()
  const it = o.item
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [onClose])
  return createPortal(
    <div className="fixed inset-0 z-[140] flex items-center justify-center p-5" role="dialog" aria-modal="true" aria-label={t('Payment confirmed')} onClick={onClose}>
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" style={{ animation: 'fade-in .25s ease' }} />
      <Confetti />
      <div className="relative w-full max-w-sm text-center" onClick={(e) => e.stopPropagation()}>
        {/* check that draws itself */}
        <div className="celebrate-pop mx-auto grid h-24 w-24 place-items-center rounded-full bg-good shadow-[0_18px_50px_-10px_rgb(var(--good)/.9)]">
          <svg viewBox="0 0 52 52" className="h-14 w-14" aria-hidden="true">
            <path d="M14 27 l8 8 l16 -18" fill="none" stroke="white" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"
              pathLength="1" className="celebrate-check" />
          </svg>
        </div>
        <h2 className="celebrate-rise mt-5 font-display text-[28px] font-bold text-white" style={{ animationDelay: '.45s' }}>{t('Payment confirmed!')}</h2>
        <p className="celebrate-rise mt-1 text-[14px] text-white/75" style={{ animationDelay: '.55s' }}>{t("You're going to the show 🎉")}</p>

        {/* ticket printing out of a slot */}
        <div className="relative mx-auto mt-6 w-full">
          <div className="relative z-10 mx-auto h-3 w-[92%] rounded-full bg-black/80 shadow-[inset_0_2px_4px_rgba(0,0,0,.8)] ring-1 ring-white/15" />
          <div className="-mt-1.5 overflow-hidden px-[6%] pb-2">
            <div className="celebrate-print relative overflow-hidden rounded-b-2xl bg-surface text-left shadow-lift">
              <div className="holo-bg h-1.5" />
              <div className="p-4">
                <p className="text-[11px] font-bold uppercase tracking-[.14em] text-accent">{it.artist_name}</p>
                <p className="mt-0.5 line-clamp-2 font-display text-[17px] font-bold leading-snug">{it.concert_title}</p>
                <ShowDate at={it.concert_starts_at} day={it.show_day} days={it.show_days} className="mt-1.5" />
                <div className="mt-3 flex items-center justify-between border-t border-dashed border-line pt-3 text-[13px]">
                  <span className="min-w-0 truncate"><b>{it.category_name}</b> × {it.quantity}{it.seat_info && <span className="text-muted"> · {it.seat_info}</span>}</span>
                  <span className="shrink-0 font-mono text-[11px] text-muted">{o.order_number}</span>
                </div>
              </div>
              <span className="celebrate-sheen pointer-events-none absolute inset-0" />
            </div>
          </div>
        </div>
        <p className="celebrate-rise mt-4 text-[13px] leading-relaxed text-white/75" style={{ animationDelay: '1.5s' }}>
          {t('Our team will send your ticket on Telegram, usually within 24 hours.')}</p>
        <button onClick={onClose} className={cls('celebrate-rise btn-holo mt-5 h-12 px-8 text-[15px]')} style={{ animationDelay: '1.6s' }}>{t('Awesome!')}</button>
      </div>
    </div>,
    document.body,
  )
}
