// Holographic showcase for the sign-in / register panel: three real concert tickets float in 3D with an
// iridescent sheen, a scan light, an orbit ring and status chips, and tilt toward the pointer.
// Transform-only animation; everything stops for prefers-reduced-motion (see .ah-* in index.css).
import { BadgeCheck, QrCode } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useT } from '../i18n'
import { api } from '../lib/api'
import { dateShort } from '../lib/format'

const PLACE = [
  { x: -96, y: 26, r: -11, z: -80, d: 250 },
  { x: 0, y: -10, r: 0, z: 0, d: 100 },
  { x: 96, y: 30, r: 11, z: -80, d: 400 },
]

function HoloTicket({ c, i }) {
  const p = PLACE[i]
  return (
    <div className="ah-in absolute inset-0" style={{ '--x': `${p.x}px`, '--y': `${p.y}px`, '--r': `${p.r}deg`, '--z': `${p.z}px`, animationDelay: `${p.d}ms`, zIndex: i === 1 ? 3 : 1 }}>
      <div className="float relative h-full w-full overflow-hidden rounded-[18px] bg-[#16122E] shadow-[0_30px_60px_-20px_rgba(0,0,0,.75)] ring-1 ring-white/20" style={{ animationDelay: `${i * -1.4}s` }}>
        <div className="relative h-[64%] overflow-hidden">
          {c?.poster_url
            ? <img src={c.poster_url} alt="" className="h-full w-full object-cover" loading="eager" />
            : <div className="h-full w-full" style={{ background: 'var(--holo)' }} />}
          <div className="absolute inset-0 bg-gradient-to-t from-[#16122E] via-transparent to-transparent" />
        </div>
        {/* perforation */}
        <div className="relative h-0">
          <span className="absolute -left-2.5 -top-2.5 h-5 w-5 rounded-full bg-[#0B0918]" />
          <span className="absolute -right-2.5 -top-2.5 h-5 w-5 rounded-full bg-[#0B0918]" />
          <span className="absolute inset-x-4 top-0 border-t border-dashed border-white/25" />
        </div>
        <div className="px-3.5 pt-3">
          <p className="text-[9px] font-bold uppercase tracking-[.18em] text-white/50">{c?.artist?.name || 'TicketNest'}</p>
          <p className="mt-0.5 line-clamp-2 text-[12.5px] font-bold leading-tight text-white">{c?.title || 'Admit one'}</p>
          {c?.starts_at && <p className="mt-1 text-[10.5px] text-white/55">{dateShort(c.starts_at)}</p>}
        </div>
        <div className="ah-sheen pointer-events-none absolute inset-0" style={{ animationDelay: `${i * -1.5}s` }} />
        {i === 1 && <div className="ah-sweep pointer-events-none absolute inset-x-0 top-0 h-1/3" />}
        <div className="pointer-events-none absolute inset-0 rounded-[18px] ring-1 ring-inset ring-white/25" />
      </div>
    </div>
  )
}

function Chip({ className, x = '0px', z, delay, float, pill, children }) {
  return (
    <div className={`ah-pop absolute ${className}`} style={{ transform: `translate3d(${x}, 0, ${z}px)`, animationDelay: `${delay}ms`, zIndex: 10 }}>
      <div className={`float flex items-center whitespace-nowrap border border-white/15 bg-white/10 font-semibold text-white backdrop-blur-md ${pill ? 'gap-1.5 rounded-full px-2.5 py-1.5 text-[11px]' : 'gap-2 rounded-2xl px-3 py-2 text-[12px]'}`}
        style={{ animationDelay: float }}>{children}</div>
    </div>
  )
}

export default function AuthHolo() {
  const { t } = useT()
  const [concerts, setConcerts] = useState([])
  const [tilt, setTilt] = useState({ x: 0, y: 0 })
  const raf = useRef(0)

  useEffect(() => {
    api('/api/home').then((d) => {
      const all = [...(d?.featured || []), ...(d?.upcoming || [])]
      const seen = new Set()
      setConcerts(all.filter((c) => c.poster_url && !seen.has(c.slug) && seen.add(c.slug)).slice(0, 3))
    }).catch(() => {})
  }, [])

  const move = (e) => {
    const r = e.currentTarget.getBoundingClientRect()
    const x = ((e.clientX - r.left) / r.width) * 2 - 1
    const y = ((e.clientY - r.top) / r.height) * 2 - 1
    cancelAnimationFrame(raf.current)
    raf.current = requestAnimationFrame(() => setTilt({ x, y }))
  }
  const cards = [0, 1, 2].map((i) => concerts[[1, 0, 2][i]] || concerts[0] || null)

  return (
    <div className="relative flex flex-1 items-center justify-center [perspective:1100px]" onPointerMove={move} onPointerLeave={() => setTilt({ x: 0, y: 0 })}>
      <div className="pointer-events-none absolute h-[280px] w-[280px] rounded-full bg-[#7C5CFF]/30 blur-[70px]" />
      <div className="ah-orbit pointer-events-none absolute h-[340px] w-[340px] rounded-full border border-white/15">
        <span className="absolute -top-1.5 left-1/2 h-3 w-3 rounded-full bg-[#FF6EC7] shadow-[0_0_14px_#FF6EC7]" />
        <span className="absolute -bottom-1 left-1/4 h-2 w-2 rounded-full bg-[#7AE6FF] shadow-[0_0_12px_#7AE6FF]" />
      </div>
      <div className="relative -mt-6 h-[250px] w-[176px] transition-transform duration-500 ease-out [transform-style:preserve-3d]"
        style={{ transform: `rotateX(${-tilt.y * 10}deg) rotateY(${tilt.x * 14}deg)` }}>
        {cards.map((c, i) => <HoloTicket key={i} c={c} i={i} />)}
        <Chip className="-left-[118px] -top-4" z={90} delay={1100} float="-1s">
          <span className="grid h-7 w-7 place-items-center rounded-full bg-[#2BB673]"><BadgeCheck className="h-4 w-4" /></span>{t('Verified listing')}
        </Chip>
        <Chip className="-right-[112px] bottom-10" z={80} delay={1300} float="-3s">
          <span className="grid h-7 w-7 place-items-center rounded-full bg-[#7C5CFF]"><QrCode className="h-4 w-4" /></span>{t('Paid with KHQR')}
        </Chip>
        <Chip className="-bottom-14 left-1/2" x="-50%" z={70} delay={1500} float="-5s" pill>
          {['ខ្មែរ', 'EN', '中文'].map((l) => <span key={l} className="rounded-full bg-white/15 px-2 py-0.5">{l}</span>)}
        </Chip>
      </div>
    </div>
  )
}
