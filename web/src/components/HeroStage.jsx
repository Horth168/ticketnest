// Home hero background: you are standing in the crowd when the lights come up. Coloured beams sweep from
// the rig while a sea of lightsticks sways in time and changes colour in waves, like synced fan lights at a
// real K-pop show. The sticks near the pointer light up and lift. One canvas at ~30 fps, paused off-screen,
// in background tabs, and drawn once (still) for "reduce motion".
import { useEffect, useRef } from 'react'

const COLORS = [[150, 105, 255], [255, 92, 190], [104, 226, 255], [255, 196, 120]]
const FOIL = ['#8FE9FF', '#C9B8FF', '#FF9AD5', '#FFE3A3']
const SW = 48, SH = 96

// one glowing lightstick: soft halo, coloured tube, white-hot core
function stick([r, g, b]) {
  const c = document.createElement('canvas')
  c.width = SW; c.height = SH
  const x = c.getContext('2d')
  x.save(); x.scale(1, 1.7)
  const halo = x.createRadialGradient(SW / 2, 24, 0, SW / 2, 24, SW / 2)
  halo.addColorStop(0, `rgba(${r},${g},${b},.75)`); halo.addColorStop(0.4, `rgba(${r},${g},${b},.22)`); halo.addColorStop(1, `rgba(${r},${g},${b},0)`)
  x.fillStyle = halo; x.fillRect(0, 0, SW, SH); x.restore()
  x.lineCap = 'round'
  x.strokeStyle = `rgba(${r},${g},${b},1)`; x.lineWidth = 11; x.beginPath(); x.moveTo(SW / 2, 26); x.lineTo(SW / 2, 56); x.stroke()
  x.strokeStyle = 'rgba(255,255,255,.85)'; x.lineWidth = 4.5; x.beginPath(); x.moveTo(SW / 2, 27); x.lineTo(SW / 2, 54); x.stroke()
  return c
}

function Crowd() {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas.getContext('2d')
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const sprites = COLORS.map(stick)
    const mouse = { x: -999, y: -999 }
    let w = 0, h = 0, dpr = 1, rows = [], foil = [], raf = 0, last = 0, start = 0, visible = true

    const build = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 1.5)
      w = canvas.clientWidth; h = canvas.clientHeight
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr)
      let seed = 23
      const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 }
      const N = 9, top = h * 0.7
      rows = Array.from({ length: N }, (_, k) => {
        const d = k / (N - 1)                       // 0 = far back, 1 = right in front of you
        const gap = 13 + d * d * 62
        return {
          d, y: top + (h - top) * Math.pow(d, 1.5) * 1.02, size: 11 + d * d * 36,
          sticks: Array.from({ length: Math.ceil(w / gap) + 2 }, (_, i) => ({
            x: (i - 0.5 + (rnd() - 0.5) * 0.7) * gap, up: rnd() * (6 + d * 26), ph: rnd() * 0.9, a: 0.6 + rnd() * 0.4, on: rnd() > 0.12,
          })),
        }
      })
      foil = Array.from({ length: w < 640 ? 14 : 30 }, (_, i) => ({
        x: rnd() * w, y: rnd() * h, v: 16 + rnd() * 30, s: 3 + rnd() * 5, ph: rnd() * 7, sp: 1 + rnd() * 2.2, c: FOIL[i % FOIL.length],
      }))
    }

    const draw = (t) => {
      const s = t / 1000
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, w, h)
      for (const f of foil) {                        // holographic confetti drifting down
        const y = (f.y + f.v * s) % (h * 1.1) - 20
        const x = f.x + Math.sin(s * 0.7 + f.ph) * 22
        const a = s * f.sp + f.ph, flip = Math.cos(a)
        ctx.setTransform(dpr * Math.cos(f.ph), dpr * Math.sin(f.ph), -dpr * Math.sin(f.ph) * flip, dpr * Math.cos(f.ph) * flip, x * dpr, y * dpr)
        ctx.globalAlpha = 0.25 + 0.55 * Math.abs(flip)
        ctx.fillStyle = f.c
        ctx.fillRect(-f.s / 2, -f.s, f.s, f.s * 2)
      }
      for (const r of rows) {
        const sw = r.size, sh = r.size * 2
        // heads and shoulders of the row, so nearer rows stand in front of farther ones
        if (r.d > 0.3) {
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
          ctx.globalAlpha = 1; ctx.fillStyle = '#080515'
          ctx.beginPath()
          for (const p of r.sticks) {
            const hx = p.x + sw * 0.5, hy = r.y + sh * 0.62 + p.up * 0.25, R = sw * 0.36
            ctx.moveTo(hx + R, hy); ctx.ellipse(hx, hy, R, R * 1.2, 0, 0, 7)
            ctx.moveTo(hx + R * 2.5, hy + R * 3); ctx.ellipse(hx, hy + R * 3, R * 2.5, R * 1.8, 0, 0, 7)
          }
          ctx.fill()
          ctx.fillRect(0, r.y + sh * 0.62 + sw * 1.3, w, h)
        }
        ctx.globalCompositeOperation = 'lighter'
        for (const p of r.sticks) {
          if (!p.on) continue
          // opening: the lights switch on from the middle of the crowd outwards
          const lit = still ? 1 : Math.min(1, Math.max(0, (s - 0.25 - Math.abs(p.x / w - 0.5) * 1.5 - (1 - r.d) * 0.35) * 4))
          if (!lit) continue
          const near = Math.max(0, 1 - Math.hypot(p.x - mouse.x, r.y - mouse.y) / 170)
          const ang = Math.sin(s * 2.1 + r.d * 1.2 + p.ph * 0.5) * 0.3
          const lift = p.up + near * 16 + Math.max(0, Math.sin(p.x * 0.006 - s * 1.5)) * (3 + r.d * 12)
          let c = (p.x / w * 2.2 + r.d * 0.35 + p.ph * 0.06 - s * 0.16) % COLORS.length
          if (c < 0) c += COLORS.length
          const i = Math.floor(c), mix = Math.max(0, (c - i - 0.8) / 0.2)
          const alpha = Math.min(1, (p.a * (0.6 + r.d * 0.5) + near * 0.5) * lit)
          const cos = Math.cos(ang) * dpr, sin = Math.sin(ang) * dpr
          ctx.setTransform(cos, sin, -sin, cos, p.x * dpr, (r.y - lift + sh * 0.5) * dpr)
          ctx.globalAlpha = alpha * (1 - mix)
          ctx.drawImage(sprites[i], -sw / 2, -sh, sw, sh)
          if (mix > 0) { ctx.globalAlpha = alpha * mix; ctx.drawImage(sprites[(i + 1) % COLORS.length], -sw / 2, -sh, sw, sh) }
        }
        ctx.globalCompositeOperation = 'source-over'
      }
      ctx.globalAlpha = 1
    }

    const loop = (t) => {
      raf = requestAnimationFrame(loop)
      if (!start) start = t
      if (!visible || document.hidden || t - last < 30) return
      last = t
      draw(t - start)
    }
    const move = (e) => { const b = canvas.getBoundingClientRect(); mouse.x = e.clientX - b.left; mouse.y = e.clientY - b.top }

    build()
    if (still) draw(4000)
    else { raf = requestAnimationFrame(loop); window.addEventListener('pointermove', move, { passive: true }) }
    const ro = new ResizeObserver(() => { if (canvas.clientWidth === w && canvas.clientHeight === h) return; build(); draw(still ? 4000 : last - start) })
    ro.observe(canvas)
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting })
    io.observe(canvas)
    return () => { cancelAnimationFrame(raf); window.removeEventListener('pointermove', move); ro.disconnect(); io.disconnect() }
  }, [])
  return <canvas ref={ref} className="absolute inset-0 h-full w-full" />
}

// left position, colour, how far it leans, seconds per sweep
const BEAMS = [
  ['4%', '124,92,255', -34, 9], ['20%', '255,92,190', -20, 11], ['38%', '104,226,255', -8, 8],
  ['60%', '150,105,255', 8, 10], ['78%', '255,92,190', 22, 9], ['95%', '104,226,255', 34, 12],
]

export default function HeroStage() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden bg-[#0B0720]" aria-hidden>
      <div className="absolute inset-0 bg-[radial-gradient(80%_75%_at_72%_0%,#4B2BB8_0%,#25145F_38%,transparent_75%)]" />
      <div className="hs-aurora" />
      {BEAMS.map(([left, c, lean, dur], i) => (
        <div key={left} className="hs-beam" style={{ left, '--lean': `${lean}deg`, animationDuration: `${dur}s`, animationDelay: `${i * -1.7}s` }}>
          <i style={{ background: `linear-gradient(rgba(${c},.62), rgba(${c},.2) 45%, transparent 88%)`, animationDelay: `${150 + i * 110}ms` }} />
        </div>
      ))}
      <div className="absolute inset-x-0 bottom-0 h-[46%] bg-[radial-gradient(60%_60%_at_55%_62%,rgba(196,91,255,.34),transparent)]" />
      <Crowd />
      {/* keeps the headline, search and small print readable over the lights */}
      <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(9,5,28,.72),rgba(9,5,28,.5)_45%,transparent_72%)]" />
    </div>
  )
}
