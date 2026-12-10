// Home hero background: you are standing in the crowd when the lights come up. Coloured beams sweep from
// the rig while fans sway with their lightsticks, which change colour in waves like synced fan lights at a
// real K-pop show. People are backlit silhouettes with different hair, height and timing.
// Lights near the pointer glow brighter. One canvas, paused off-screen and in background tabs, and
// drawn once (still) for "reduce motion".
import { useEffect, useLayoutEffect, useRef, useSyncExternalStore } from 'react'
import { cls } from '../lib/format'

const COLORS = [[150, 105, 255], [255, 92, 190], [104, 226, 255], [255, 178, 120]]
const FOIL = ['#8FE9FF', '#C9B8FF', '#FF9AD5', '#FFE3A3']
const TAU = Math.PI * 2

// a glowing lightstick globe: wide soft halo, coloured ball, bright centre
function globe([r, g, b]) {
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const x = c.getContext('2d')
  const halo = x.createRadialGradient(64, 64, 0, 64, 64, 64)
  halo.addColorStop(0, `rgba(${r},${g},${b},.85)`); halo.addColorStop(0.22, `rgba(${r},${g},${b},.42)`)
  halo.addColorStop(0.5, `rgba(${r},${g},${b},.13)`); halo.addColorStop(1, `rgba(${r},${g},${b},0)`)
  x.fillStyle = halo; x.fillRect(0, 0, 128, 128)
  const ball = x.createRadialGradient(64, 62, 0, 64, 64, 17)
  ball.addColorStop(0, `rgba(${(r + 510) / 3},${(g + 510) / 3},${(b + 510) / 3},1)`); ball.addColorStop(0.45, `rgba(${(r + 128) / 1.5},${(g + 128) / 1.5},${(b + 128) / 1.5},1)`)
  ball.addColorStop(0.82, `rgba(${r},${g},${b},.95)`); ball.addColorStop(1, `rgba(${r},${g},${b},0)`)
  x.fillStyle = ball; x.fillRect(40, 40, 48, 48)
  return c
}

// One person from behind, drawn in a 120 x 230 box: head, neck, sloping shoulders, then their hair.
function shape(x, kind) {
  x.beginPath()
  x.moveTo(52, 44)
  x.bezierCurveTo(52, 58, 49, 62, 38, 66); x.bezierCurveTo(24, 70, 18, 76, 15, 92); x.bezierCurveTo(11, 120, 12, 170, 12, 230)
  x.lineTo(108, 230); x.bezierCurveTo(108, 170, 109, 120, 105, 92); x.bezierCurveTo(102, 76, 96, 70, 82, 66); x.bezierCurveTo(71, 62, 68, 58, 68, 44)
  x.closePath(); x.fill()
  x.beginPath(); x.ellipse(60, 33, 14, 18, 0, 0, TAU); x.fill()
  x.beginPath()
  if (kind === 0) {                                  // short, slightly messy hair
    x.moveTo(45, 38); x.bezierCurveTo(41, 20, 49, 11, 58, 12); x.bezierCurveTo(62, 9, 66, 11, 68, 13); x.bezierCurveTo(78, 16, 79, 28, 75, 39)
    x.bezierCurveTo(72, 47, 66, 49, 60, 49); x.bezierCurveTo(53, 49, 48, 47, 45, 38)
  } else if (kind === 1) {                           // long straight hair over the back
    x.moveTo(60, 12); x.bezierCurveTo(43, 11, 41, 28, 42, 44); x.bezierCurveTo(42, 62, 37, 82, 39, 100); x.bezierCurveTo(50, 107, 70, 107, 80, 101)
    x.bezierCurveTo(83, 82, 78, 62, 78, 44); x.bezierCurveTo(79, 28, 77, 11, 60, 12)
  } else if (kind === 2) {                           // bun
    x.ellipse(60, 31, 16, 18, 0, 0, TAU); x.moveTo(72, 10); x.ellipse(62, 10, 10, 8, 0.2, 0, TAU)
  } else if (kind === 3) {                           // ponytail falling to one side
    x.ellipse(60, 31, 16, 18, 0, 0, TAU); x.moveTo(58, 22); x.bezierCurveTo(74, 20, 77, 40, 74, 56); x.bezierCurveTo(73, 70, 68, 80, 62, 86)
    x.bezierCurveTo(63, 70, 58, 58, 58, 46); x.closePath()
  } else if (kind === 4) {                           // bob
    x.moveTo(60, 13); x.bezierCurveTo(42, 12, 41, 28, 40, 42); x.bezierCurveTo(39, 52, 39, 56, 43, 57); x.bezierCurveTo(54, 60, 67, 60, 77, 57)
    x.bezierCurveTo(81, 55, 81, 51, 80, 42); x.bezierCurveTo(79, 28, 78, 12, 60, 13)
  } else if (kind === 5) {                           // cap worn backwards
    x.moveTo(44, 34); x.bezierCurveTo(43, 16, 51, 11, 60, 11); x.bezierCurveTo(69, 11, 77, 16, 76, 34); x.bezierCurveTo(76, 39, 70, 41, 60, 41); x.bezierCurveTo(50, 41, 44, 39, 44, 34)
  } else {                                           // wavy, loose long hair
    x.moveTo(61, 11); x.bezierCurveTo(42, 10, 38, 26, 40, 38); x.bezierCurveTo(41, 48, 34, 56, 36, 66); x.bezierCurveTo(38, 76, 34, 80, 40, 88)
    x.bezierCurveTo(50, 94, 70, 95, 80, 88); x.bezierCurveTo(86, 80, 81, 74, 84, 65); x.bezierCurveTo(86, 55, 79, 48, 80, 38); x.bezierCurveTo(82, 24, 78, 11, 61, 11)
  }
  x.fill()
}
const KINDS = 7

// silhouette with a thin edge of stage light on top; `res` below 1 leaves it slightly out of focus
function person(kind, body, rim, res) {
  const c = document.createElement('canvas')
  c.width = Math.ceil(120 * res); c.height = Math.ceil(230 * res)
  const x = c.getContext('2d')
  x.scale(res, res)
  x.fillStyle = rim; shape(x, kind)
  x.globalCompositeOperation = 'source-atop'
  x.translate(0, 2.2); x.fillStyle = body; shape(x, kind)
  return c
}

// rows of people, far to near: size, height of their heads in the hero, body colour, edge light
const PEOPLE = [
  [0.17, 0.765, '#2B1A5C', '#6C48C4'], [0.25, 0.795, '#21134A', '#6540BA'], [0.37, 0.832, '#170C36', '#6A44B8'], [0.56, 0.878, '#0E0724', '#5A38A0'], [0.86, 0.915, '#070312', '#3A2270'],
]

// with an artist's own colours the silhouettes pick up that colour instead of purple
const shade = (c, k) => '#' + c.map((v, i) => Math.round(Math.min(255, v * k + [8, 6, 16][i])).toString(16).padStart(2, '0')).join('')
const peopleIn = (c) => PEOPLE.map(([size, top], k) => [size, top, shade(c, [0.17, 0.12, 0.075, 0.04, 0.015][k]), shade(c, [0.5, 0.48, 0.45, 0.36, 0.24][k])])

// colours and mood are fixed once mounted; give the stage a `key` to change them
function Crowd({ colors, cheer }) {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas.getContext('2d')
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const palette = colors || COLORS, people = colors ? peopleIn(colors[0]) : PEOPLE
    const lights = palette.map(globe)
    const jump = cheer ? 13 : 2.6, tempo = cheer ? 2.6 : 1.75
    const mouse = { x: -999, y: -999 }
    let w = 0, h = 0, dpr = 1, rows = [], far = [], foil = [], raf = 0, last = 0, clock = 0, born = 0, age = 0, cost = 0, visible = true

    const build = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 1.5)
      w = canvas.clientWidth; h = canvas.clientHeight
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr)
      let seed = 41
      const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 }
      const zoom = (w < 640 ? 0.8 : 1) * Math.max(0.5, Math.min(1, h / 620))
      rows = people.map(([size, top, body, rim], k) => {
        const sc = size * zoom, fans = []
        // the closest row is a little out of focus, like a camera focused on the stage
        const sprites = Array.from({ length: KINDS }, (_, i) => person(i, body, rim, k === 4 ? 0.5 : Math.max(0.5, sc * dpr * 1.2)))
        let x = -40 * sc, prev = -1
        while (x < w + 60 * sc) {
          let kind = Math.floor(rnd() * KINDS)
          if (kind === prev) kind = (kind + 1) % KINDS
          prev = kind
          fans.push({
            x, kind, sc: sc * (0.88 + rnd() * 0.24), y: (rnd() - 0.5) * 34 * sc, flip: rnd() > 0.5 ? 1 : -1, lean: (rnd() - 0.5) * 0.1,
            hold: rnd() < 0.7, side: rnd() > 0.5 ? 1 : -1,
            ph: rnd() * 1.1, amp: 0.13 + rnd() * 0.2, wander: rnd() * TAU, reach: 0.72 + rnd() * 0.34, bright: 0.75 + rnd() * 0.25,
          })
          x += sc * (70 + rnd() * 52)
        }
        return { sc, y: h * top, d: k / 4, sprites, fans, body }
      })
      // the far stands: hundreds of tiny lights
      far = Array.from({ length: Math.round(w / 4.6) }, () => {
        const d = rnd()
        return { x: rnd() * w, y: h * (0.655 + d * 0.125), r: 5 + d * 8, ph: rnd() * TAU, a: 0.35 + rnd() * 0.5 }
      })
      foil = Array.from({ length: w < 640 ? 12 : 26 }, (_, i) => ({
        x: rnd() * w, y: rnd() * h, v: 16 + rnd() * 30, s: 3 + rnd() * 4, ph: rnd() * 7, sp: 1 + rnd() * 2.2, c: FOIL[i % FOIL.length],
      }))
    }

    // the opening: lights switch on from the middle of the arena outwards
    const on = (x, d) => { const k = still ? 1 : Math.min(1, Math.max(0, (age - 0.3 - Math.abs(x / w - 0.5) * 1.6 - (1 - d) * 0.4) * 2.2)); return k * k * (3 - 2 * k) }
    const glow = (x, y, size, alpha, d, ph, s) => {
      let c = (x / w * 1.7 + d * 0.5 + ph * 0.12 - s * 0.13) % palette.length
      if (c < 0) c += palette.length
      const i = Math.floor(c), m = Math.max(0, (c - i - 0.65) / 0.35), mix = m * m * (3 - 2 * m)
      ctx.globalAlpha = alpha * (1 - mix); ctx.drawImage(lights[i], x - size / 2, y - size / 2, size, size)
      if (mix > 0.01) { ctx.globalAlpha = alpha * mix; ctx.drawImage(lights[(i + 1) % palette.length], x - size / 2, y - size / 2, size, size) }
    }

    const draw = (s) => {
      if (!w || !h) return
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, w, h)
      for (const f of foil) {                        // holographic confetti drifting down
        const y = (f.y + f.v * s) % (h * 1.1) - 20, x = f.x + Math.sin(s * 0.7 + f.ph) * 22
        const flip = Math.cos(s * f.sp + f.ph), cos = Math.cos(f.ph) * dpr, sin = Math.sin(f.ph) * dpr
        ctx.setTransform(cos, sin, -sin * flip, cos * flip, x * dpr, y * dpr)
        ctx.globalAlpha = 0.25 + 0.55 * Math.abs(flip)
        ctx.fillStyle = f.c
        ctx.fillRect(-f.s / 2, -f.s, f.s, f.s * 2)
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.globalCompositeOperation = 'lighter'
      for (const p of far) glow(p.x + Math.sin(s * 1.7 + p.ph) * 1.6, p.y, p.r, p.a * on(p.x, 0), 0, p.ph * 0.2, s)
      ctx.globalCompositeOperation = 'source-over'

      for (const r of rows) {
        const lit = []
        // the crowd closes up below shoulder height
        const fill = ctx.createLinearGradient(0, r.y + 62 * r.sc, 0, r.y + 118 * r.sc)
        fill.addColorStop(0, r.body + '00'); fill.addColorStop(1, r.body)
        ctx.globalAlpha = 1; ctx.fillStyle = fill; ctx.fillRect(0, r.y + 62 * r.sc, w, h)
        ctx.lineCap = ctx.lineJoin = 'round'
        for (const p of r.fans) {
          // everyone follows the same song, but nobody moves exactly alike
          const beat = s * tempo + p.ph + r.d * 0.6
          const ease = 0.75 + 0.25 * Math.sin(s * 0.31 + p.wander)
          const sway = Math.sin(beat) * ease
          const x = p.x + sway * 5 * p.sc, y = r.y + p.y - Math.abs(Math.cos(beat)) * jump * p.sc
          const tilt = p.lean + sway * 0.035
          const cos = Math.cos(tilt) * p.sc * dpr, sin = Math.sin(tilt) * p.sc * dpr
          ctx.globalAlpha = 1
          if (p.hold) {
            // shoulder -> elbow -> hand, in the person's own units
            const near = Math.max(0, 1 - Math.hypot(x - mouse.x, y - 40 * p.sc - mouse.y) / 160)
            const a = sway * p.amp + Math.sin(s * 0.5 + p.wander) * 0.06
            const up = p.reach + near * 0.14
            const sx = 33 * p.side, sy = 82
            const ex = sx + Math.sin(0.42 * p.side + a * 0.5) * 40, ey = sy - Math.cos(0.42 * p.side + a * 0.5) * 40 * up
            const fa = a * 1.5 - 0.12 * p.side
            const hx = ex + Math.sin(fa) * 42, hy = ey - Math.cos(fa) * 42 * up
            ctx.setTransform(cos, sin, -sin, cos, x * dpr, y * dpr)
            ctx.strokeStyle = r.body
            ctx.lineWidth = 15; ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.stroke()
            ctx.lineWidth = 10.5; ctx.beginPath(); ctx.moveTo(ex, ey); ctx.lineTo(hx, hy); ctx.stroke()
            ctx.fillStyle = r.body; ctx.beginPath(); ctx.ellipse(hx, hy - 2, 7.5, 8.5, fa, 0, TAU); ctx.fill()
            const tx = hx + Math.sin(fa) * 25, ty = hy - Math.cos(fa) * 25
            ctx.strokeStyle = 'rgba(214,204,245,.5)'; ctx.lineWidth = 4.5; ctx.beginPath(); ctx.moveTo(hx, hy); ctx.lineTo(tx, ty); ctx.stroke()
            lit.push([x + (tx * cos - ty * sin) / dpr, y + (tx * sin + ty * cos) / dpr, p, near])
          }
          ctx.globalAlpha = 1
          ctx.setTransform(cos * p.flip, sin * p.flip, -sin, cos, x * dpr, y * dpr)
          ctx.drawImage(r.sprites[p.kind], -60, 0, 120, 230)
        }
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
        ctx.globalCompositeOperation = 'lighter'
        for (const [x, y, p, near] of lit) glow(x, y, (150 + near * 45) * p.sc, Math.min(1, p.bright + near * 0.3) * on(x, r.d), r.d, p.ph, s)
        ctx.globalCompositeOperation = 'source-over'
      }
      ctx.globalAlpha = 1
    }

    const loop = (t) => {
      if (!canvas.isConnected) return              // page closed
      raf = requestAnimationFrame(loop)
      if (!w || !h) return
      if (!visible || document.hidden) { last = t; return }
      if (t - last < (cost > 9 ? 31 : 15)) return    // 60 frames a second, or 30 where drawing is slow
      born = born || t
      age = (t - born) / 1000                        // real time, so the lights come on promptly on any device
      clock += Math.min(0.05, (t - last) / 1000)     // never jumps after a pause
      last = t
      const t0 = performance.now()
      draw(clock)
      cost += (performance.now() - t0 - cost) * 0.1
    }
    const move = (e) => { const b = canvas.getBoundingClientRect(); mouse.x = e.clientX - b.left; mouse.y = e.clientY - b.top }

    build()
    if (still) draw(6)
    else { raf = requestAnimationFrame(loop); window.addEventListener('pointermove', move, { passive: true }) }
    // a canvas with no size (page closing, or hidden) is skipped: there is nothing to draw on
    const ro = new ResizeObserver(() => { if (!canvas.isConnected || !canvas.clientWidth || !canvas.clientHeight || (canvas.clientWidth === w && canvas.clientHeight === h)) return; build(); draw(still ? 6 : clock) })
    ro.observe(canvas)
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting })
    io.observe(canvas)
    return () => { cancelAnimationFrame(raf); window.removeEventListener('pointermove', move); ro.disconnect(); io.disconnect() }
  }, [])
  return <canvas ref={ref} className="absolute inset-0 h-full w-full" />
}

// left position, which colour, how far it leans, seconds per sweep
const BEAMS = [['4%', 0, -34, 9], ['20%', 1, -20, 11], ['38%', 2, -8, 8], ['60%', 0, 8, 10], ['78%', 1, 22, 9], ['95%', 2, 34, 12]]

export default function HeroStage({ colors, crowd = true, cheer = false, scrim = true }) {
  const c = colors || COLORS, main = c[0].join(',')
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" style={{ background: colors ? '#08060F' : '#0B0720' }} aria-hidden>
      <div className="absolute inset-0" style={{ background: colors
        ? `radial-gradient(80% 85% at 72% 0%, rgba(${main},.42), rgba(${main},.13) 45%, transparent 78%)`
        : 'radial-gradient(80% 75% at 72% 0%, #4B2BB8 0%, #25145F 38%, transparent 75%)' }} />
      {!colors && <div className="hs-aurora" />}
      {BEAMS.map(([left, k, lean, dur], i) => (
        <div key={left} className="hs-beam" style={{ left, '--lean': `${lean}deg`, animationDuration: `${cheer ? dur / 2 : dur}s`, animationDelay: `${i * -1.7}s` }}>
          <i style={{ background: `linear-gradient(rgba(${c[k % c.length]},.62), rgba(${c[k % c.length]},.2) 45%, transparent 88%)`, animationDelay: `${150 + i * 110}ms` }} />
        </div>
      ))}
      {crowd && <div className="absolute inset-x-0 bottom-0 h-[46%]" style={{ background: `radial-gradient(60% 60% at 55% 62%, rgba(${colors ? main : '196,91,255'},.34), transparent)` }} />}
      {crowd && <Crowd colors={colors} cheer={cheer} />}
      {/* keeps headlines, search and small print readable over the lights */}
      {scrim && <div className="absolute inset-0 bg-[linear-gradient(90deg,rgba(9,5,28,.72),rgba(9,5,28,.5)_45%,transparent_72%)]" />}
    </div>
  )
}

// The website's top bar floats over a stage when the page starts with one (see Layout).
let stages = 0
const watchers = new Set()
const change = (n) => { stages += n; watchers.forEach((f) => f()) }
const watch = (f) => { watchers.add(f); return () => watchers.delete(f) }
export const useOnStage = () => useSyncExternalStore(watch, () => stages > 0)

// A stage as the first thing on a page: it runs up behind the top bar (--bar is not set in the Telegram app, which has none).
// With `fill` the stage takes the whole phone screen and stays in place while the page's content scrolls over it.
export function StageBanner({ children, className = '', fill = false, ...stage }) {
  useLayoutEffect(() => { change(1); return () => change(-1) }, [])
  return (
    <section className={cls('relative text-white', fill ? 'stage-fill overflow-clip' : 'overflow-hidden', className)} style={{ marginTop: 'calc(-1 * var(--bar, 0px))', paddingTop: 'var(--bar, 0px)' }}>
      {fill ? <div className="absolute inset-0"><div className="stage-screen sticky top-0"><HeroStage {...stage} /></div></div> : <HeroStage {...stage} />}
      {children}
    </section>
  )
}
