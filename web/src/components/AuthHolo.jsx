// Holographic showcase for the sign-in / register panel: three TicketNest tickets float in 3D with an
// iridescent sheen, a scan light, an orbit ring and status chips, and tilt toward the pointer.
// The tickets are timeless brand art (no real events), so the panel never goes out of date.
// Transform-only animation; everything stops for prefers-reduced-motion (see .ah-* in index.css).
import { BadgeCheck, QrCode } from 'lucide-react'
import { useRef, useState } from 'react'
import { useT } from '../i18n'

const PLACE = [
  { x: -96, y: 26, r: -11, z: -80, d: 250 },
  { x: 0, y: -10, r: 0, z: 0, d: 100 },
  { x: 96, y: 30, r: 11, z: -80, d: 400 },
]

// abstract art for the top of each ticket: light beams, a holographic disc, sound bars
function Art({ kind }) {
  if (kind === 'beams') return (
    <div className="absolute inset-0" style={{ background: 'radial-gradient(120% 80% at 50% 110%, #FF6EC7 0%, #7C5CFF 40%, #1B1340 75%)' }}>
      <div className="absolute inset-0" style={{ background: 'conic-gradient(from 150deg at 50% 105%, transparent 0deg, rgba(255,255,255,.35) 8deg, transparent 16deg, transparent 26deg, rgba(122,230,255,.4) 32deg, transparent 40deg, transparent 50deg, rgba(255,255,255,.3) 56deg, transparent 64deg)' }} />
      <div className="absolute inset-x-0 bottom-0 h-10" style={{ background: 'repeating-radial-gradient(circle at 50% 140%, rgba(0,0,0,.55) 0 5px, transparent 5px 11px)' }} />
    </div>
  )
  if (kind === 'disc') return (
    <div className="absolute inset-0 grid place-items-center bg-[#1B1340]">
      <div className="grid h-[112px] w-[112px] place-items-center rounded-full shadow-[0_0_40px_rgba(196,91,255,.6)]" style={{ background: 'conic-gradient(#7AE6FF, #C45BFF, #FF6EC7, #FFE38A, #7AE6FF)' }}>
        <div className="h-7 w-7 rounded-full bg-[#1B1340] ring-4 ring-white/30" />
      </div>
    </div>
  )
  return (
    <div className="absolute inset-0 flex items-end justify-center gap-[5px] px-4 pb-5" style={{ background: 'linear-gradient(160deg, #3B2A9E, #1B1340 70%)' }}>
      {[30, 55, 80, 45, 95, 65, 40, 75, 50, 28].map((h, k) => <span key={k} className="w-[9px] rounded-full" style={{ height: `${h}%`, background: 'linear-gradient(180deg, #7AE6FF, #C45BFF 60%, #FF6EC7)' }} />)}
    </div>
  )
}

const TICKETS = [
  { art: 'disc', tier: 'CAT 1', note: 'Seated' },
  { art: 'beams', tier: 'VIP Standing', note: 'Admit one' },
  { art: 'bars', tier: 'CAT 2', note: 'Standing' },
]

function HoloTicket({ i }) {
  const { t } = useT()
  const p = PLACE[i]
  const tk = TICKETS[i]
  return (
    <div className="ah-in absolute inset-0" style={{ '--x': `${p.x}px`, '--y': `${p.y}px`, '--r': `${p.r}deg`, '--z': `${p.z}px`, animationDelay: `${p.d}ms`, zIndex: i === 1 ? 3 : 1 }}>
      <div className="float relative h-full w-full overflow-hidden rounded-[18px] bg-[#16122E] shadow-[0_30px_60px_-20px_rgba(0,0,0,.75)] ring-1 ring-white/20" style={{ animationDelay: `${i * -1.4}s` }}>
        <div className="relative h-[64%] overflow-hidden">
          <Art kind={tk.art} />
          <span className="absolute left-3 top-3 rounded-full bg-black/30 px-2 py-0.5 text-[9px] font-bold uppercase tracking-[.16em] text-white/85 backdrop-blur">{t('Admit one')}</span>
        </div>
        <div className="relative h-0">
          <span className="absolute -left-2.5 -top-2.5 h-5 w-5 rounded-full bg-[#0B0918]" />
          <span className="absolute -right-2.5 -top-2.5 h-5 w-5 rounded-full bg-[#0B0918]" />
          <span className="absolute inset-x-4 top-0 border-t border-dashed border-white/25" />
        </div>
        <div className="flex items-end justify-between gap-2 px-3.5 pt-3">
          <div className="min-w-0">
            <p className="text-[9px] font-bold uppercase tracking-[.18em] text-white/50">TicketNest</p>
            <p className="mt-0.5 text-[14px] font-bold leading-tight text-white">{tk.tier}</p>
            <p className="mt-0.5 text-[10.5px] text-white/55">{t(tk.note)}</p>
          </div>
          <span className="mb-0.5 h-7 w-9 shrink-0 opacity-70" style={{ background: 'repeating-linear-gradient(90deg, #fff 0 2px, transparent 2px 4px, #fff 4px 5px, transparent 5px 8px)' }} />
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
  const [tilt, setTilt] = useState({ x: 0, y: 0 })
  const raf = useRef(0)

  const move = (e) => {
    const r = e.currentTarget.getBoundingClientRect()
    const x = ((e.clientX - r.left) / r.width) * 2 - 1
    const y = ((e.clientY - r.top) / r.height) * 2 - 1
    cancelAnimationFrame(raf.current)
    raf.current = requestAnimationFrame(() => setTilt({ x, y }))
  }

  return (
    <div className="relative flex flex-1 items-center justify-center [perspective:1100px]" onPointerMove={move} onPointerLeave={() => setTilt({ x: 0, y: 0 })}>
      <div className="pointer-events-none absolute h-[280px] w-[280px] rounded-full bg-[#7C5CFF]/30 blur-[70px]" />
      <div className="ah-orbit pointer-events-none absolute h-[340px] w-[340px] rounded-full border border-white/15">
        <span className="absolute -top-1.5 left-1/2 h-3 w-3 rounded-full bg-[#FF6EC7] shadow-[0_0_14px_#FF6EC7]" />
        <span className="absolute -bottom-1 left-1/4 h-2 w-2 rounded-full bg-[#7AE6FF] shadow-[0_0_12px_#7AE6FF]" />
      </div>
      <div className="relative -mt-6 h-[250px] w-[176px] transition-transform duration-500 ease-out [transform-style:preserve-3d]"
        style={{ transform: `rotateX(${-tilt.y * 10}deg) rotateY(${tilt.x * 14}deg)` }}>
        {[0, 1, 2].map((i) => <HoloTicket key={i} i={i} />)}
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
