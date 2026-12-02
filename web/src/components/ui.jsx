import { createPortal } from 'react-dom'
import { CalendarDays, Eye, EyeOff, Loader2, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useT } from '../i18n'
import { cls, dateLong, LISTING_STATUS, ORDER_STATUS, time } from '../lib/format'

export function Logo({ className = '', compact = false }) {
  return (
    <span className={cls('inline-flex items-center gap-2 font-display text-[19px] font-bold tracking-tight', className)}>
      <svg viewBox="0 0 64 64" className="h-7 w-7 shrink-0" aria-hidden>
        <rect width="64" height="64" rx="16" className="fill-ink" />
        <path d="M18 22h28v6H35v18h-6V28H18z" className="fill-bg" />
        <circle cx="46" cy="44" r="5" className="fill-accent" />
      </svg>
      {!compact && <span>Ticket<span className="text-accent">Nest</span></span>}
    </span>
  )
}

const TONES = {
  good: 'bg-good/10 text-good', warn: 'bg-warn/10 text-warn', bad: 'bg-bad/10 text-bad',
  accent: 'bg-accent/10 text-accent', muted: 'bg-muted/10 text-muted',
}
export function Badge({ tone = 'muted', children, className = '' }) {
  return <span className={cls('inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-[12px] font-semibold', TONES[tone], className)}>{children}</span>
}
export function OrderBadge({ status }) {
  const { t } = useT()
  const [label, tone] = ORDER_STATUS[status] || [status, 'muted']
  return <Badge tone={tone}>{t(label)}</Badge>
}
export function ListingBadge({ status }) {
  const { t } = useT()
  const [label, tone] = LISTING_STATUS[status] || [status, 'muted']
  return <Badge tone={tone}>{t(label)}</Badge>
}

const AV_COLORS = ['#6D4BFF', '#E0457B', '#0EA5E9', '#F59E0B', '#10B981', '#8B5CF6']
export function Avatar({ user, size = 36, className = '' }) {
  const name = user?.full_name || '?'
  const initials = name.split(' ').filter(Boolean).map((w) => w[0]).join('').slice(0, 2).toUpperCase()
  const color = AV_COLORS[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % AV_COLORS.length]
  return user?.avatar_url
    ? <img src={user.avatar_url} alt="" width={size} height={size} className={cls('shrink-0 rounded-full object-cover', className)} style={{ width: size, height: size }} />
    : <span className={cls('grid shrink-0 place-items-center rounded-full font-semibold text-white', className)}
        style={{ width: size, height: size, background: color, fontSize: size * 0.38 }}>{initials}</span>
}

export const Spinner = ({ className = 'h-5 w-5' }) => <Loader2 className={cls('animate-spin', className)} aria-label="Loading" />

export function Loading({ label }) {
  const { t } = useT()
  return <div className="flex items-center justify-center gap-2 py-20 text-sm text-muted"><Spinner /> {label || t('Loading…')}</div>
}

export const Skeleton = ({ className = '' }) => <div className={cls('skeleton', className)} />

// Placeholder rows while a list loads (orders, listings, tickets).
export function SkeletonList({ n = 3 }) {
  return (
    <div className="space-y-3" aria-busy="true">
      {Array.from({ length: n }, (_, i) => (
        <div key={i} className="card flex items-center gap-4 p-4">
          <Skeleton className="h-14 w-14 shrink-0" />
          <div className="flex-1 space-y-2"><Skeleton className="h-4 w-3/5" /><Skeleton className="h-3 w-2/5" /></div>
          <Skeleton className="h-6 w-16 !rounded-full" />
        </div>
      ))}
    </div>
  )
}

export function Empty({ icon: Icon, title, children, action }) {
  return (
    <div className="card relative flex flex-col items-center overflow-hidden px-6 py-14 text-center">
      <div className="pointer-events-none absolute left-1/2 top-6 h-32 w-32 -translate-x-1/2 rounded-full bg-accent/15 blur-3xl" />
      {Icon && (
        <div className="relative mb-5">
          <span className="absolute -inset-3 rounded-full border border-dashed border-accent/30" />
          <div className="holo-bg grid h-16 w-16 place-items-center rounded-full text-white shadow-[0_14px_30px_-10px_rgba(214,90,200,.7)]"><Icon className="h-7 w-7" /></div>
        </div>
      )}
      <p className="relative font-display text-xl font-bold">{title}</p>
      {children && <p className="relative mt-2 max-w-sm text-sm leading-relaxed text-muted">{children}</p>}
      {action && <div className="relative mt-6">{action}</div>}
    </div>
  )
}

export function ErrorNote({ error }) {
  if (!error) return null
  return <p role="alert" className="rounded-xl border border-bad/25 bg-bad/5 px-3.5 py-2.5 text-sm text-bad">{String(error.message || error)}</p>
}

export function Field({ label, hint, error, children, className = '' }) {
  return (
    <label className={cls('block', className)}>
      {label && <span className="label">{label}</span>}
      {children}
      {error ? <span className="mt-1 block text-[12px] text-bad">{error}</span> : hint ? <span className="mt-1 block text-[12px] text-muted">{hint}</span> : null}
    </label>
  )
}

export function PasswordInput({ value, onChange, autoComplete = 'current-password', ...rest }) {
  const [show, setShow] = useState(false)
  return (
    <div className="relative">
      <input className="input pr-11" type={show ? 'text' : 'password'} value={value} onChange={onChange} autoComplete={autoComplete} {...rest} />
      <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'}
        className="absolute inset-y-0 right-0 grid w-11 place-items-center text-muted hover:text-ink">
        {show ? <EyeOff className="h-[18px] w-[18px]" /> : <Eye className="h-[18px] w-[18px]" />}
      </button>
    </div>
  )
}

export function Modal({ open, onClose, title, children, wide = false }) {
  useEffect(() => {
    if (!open) return
    const k = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', k)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { window.removeEventListener('keydown', k); document.body.style.overflow = prev }
  }, [open, onClose])
  if (!open) return null
  // Rendered into <body> so it is always centred on the screen, never inside an animated parent.
  return createPortal(
    <div className="fixed inset-0 z-[90] flex items-end justify-center pt-[calc(var(--safe-top)+12px)] sm:items-center sm:p-6" onClick={onClose}>
      <div className="absolute inset-0 bg-black/55 backdrop-blur-[2px]" style={{ animation: 'fade-in .2s ease' }} />
      <div role="dialog" aria-modal="true" aria-label={typeof title === 'string' ? title : undefined} onClick={(e) => e.stopPropagation()}
        style={{ animation: 'sheet-up .32s cubic-bezier(.2,.8,.2,1)' }}
        className={cls('relative flex max-h-[calc(100dvh-var(--safe-top)-12px)] w-full flex-col overflow-hidden rounded-t-[28px] border border-line bg-surface shadow-lift',
          'sm:max-h-[calc(100dvh-3rem)] sm:rounded-3xl', wide ? 'sm:max-w-2xl' : 'sm:max-w-md')}>
        <div className="mx-auto mt-2.5 h-1.5 w-10 shrink-0 rounded-full bg-line sm:hidden" />
        <div className="flex shrink-0 items-center justify-between gap-4 border-b border-line px-5 py-3 sm:px-6 sm:py-4">
          <h3 className="min-w-0 truncate text-lg font-semibold">{title}</h3>
          <button onClick={onClose} className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-raised text-muted transition hover:text-ink active:scale-90" aria-label="Close"><X className="h-[18px] w-[18px]" /></button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 pb-[calc(20px+var(--safe-bottom))] pt-4 sm:px-6 sm:pb-6">{children}</div>
      </div>
    </div>,
    document.body,
  )
}

// Poster fallback when the admin hasn't uploaded one: a calm duotone tile with stage beams.
const HUES = [258, 340, 200, 20, 160, 290, 230]
/** Concert poster. By default the whole poster is shown (never cropped): it sits centred over a blurred,
 *  darkened copy of itself that fills the rest of the frame, so every card keeps the same size whatever
 *  the poster's shape (tall Instagram posters, wide banners, square images). fit={false} crops to fill. */
export function Poster({ src, title, artist, className = '', fit = true }) {
  const [failed, setFailed] = useState(false)
  if (src && !failed) {
    const alt = title || artist || 'Concert poster'
    if (!fit) return <img src={src} alt={alt} loading="lazy" onError={() => setFailed(true)} className={cls('h-full w-full object-cover', className)} />
    return (
      <div className="relative h-full w-full overflow-hidden bg-[#0A0910]">
        <img src={src} alt="" aria-hidden loading="lazy" className="absolute inset-0 h-full w-full scale-110 object-cover opacity-60 blur-2xl" />
        <span className="absolute inset-0 bg-black/25" />
        <img src={src} alt={alt} loading="lazy" onError={() => setFailed(true)}
          className={cls('relative h-full w-full object-contain drop-shadow-[0_8px_24px_rgba(0,0,0,.45)]', className)} />
      </div>
    )
  }
  const seed = [...(artist || title || 'T')].reduce((a, c) => a + c.charCodeAt(0), 0)
  const h = HUES[seed % HUES.length]
  return (
    <div className={cls('relative h-full w-full overflow-hidden', className)} style={{ background: `hsl(${h} 30% 14%)`, containerType: 'inline-size' }} aria-label={title}>
      <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 h-full w-full" aria-hidden>
        {[60, 160, 250, 340].map((x, i) => (
          <polygon key={x} points={`${x},0 ${x + 14},0 ${200 + (i - 1.5) * 70},300 ${200 + (i - 1.5) * 70 - 40},300`}
            fill={`hsl(${h} 80% 70%)`} opacity={0.08 + (i % 2) * 0.05} />
        ))}
        <path d="M0 300 Q 40 255 80 280 T 160 270 T 240 282 T 320 266 T 400 280 V300Z" fill={`hsl(${h} 25% 8%)`} />
      </svg>
      <div className="absolute inset-x-0 bottom-0 p-4">
        <p className="font-display text-2xl font-bold leading-none text-white/95">{artist || title}</p>
      </div>
    </div>
  )
}

export function Countdown({ seconds, onDone }) {
  const [left, setLeft] = useState(seconds)
  useEffect(() => setLeft(seconds), [seconds])
  useEffect(() => {
    if (left <= 0) { onDone?.(); return }
    const t = setTimeout(() => setLeft((s) => s - 1), 1000)
    return () => clearTimeout(t)
  }, [left, onDone])
  const m = Math.floor(Math.max(0, left) / 60), s = Math.max(0, left) % 60
  return <span className="tabular-nums">{m}:{String(s).padStart(2, '0')}</span>
}

export function Stat({ label, value, hint }) {
  return (
    <div className="card p-4">
      <p className="text-[12px] font-medium text-muted">{label}</p>
      <p className="mt-1 font-display text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="mt-0.5 text-[12px] text-muted">{hint}</p>}
    </div>
  )
}

export function Row({ k, v, strong }) {
  return (
    <div className={cls('flex items-baseline justify-between gap-4 py-1.5 text-sm', strong && 'border-t border-line pt-3 text-base font-semibold')}>
      <span className={cls('shrink-0', !strong && 'text-muted')}>{k}</span><span className="min-w-0 text-right tabular-nums [overflow-wrap:anywhere]">{v}</span>
    </div>
  )
}

/** The show date a ticket is for, highlighted so buyers can't miss it: "Day 1 · Sat 12 Dec 2026 · 19:00"
 *  on multi-day concerts, "Sat 16 Jan 2027 · 19:00" otherwise. */
export function ShowDate({ at, day = null, days = 1, size = 'sm', className = '' }) {
  const { t } = useT()
  if (!at) return null
  const multi = day && days > 1
  return (
    <span className={cls('inline-flex max-w-full items-center gap-1.5 rounded-full font-semibold',
      multi ? 'bg-accent text-white' : 'bg-accent/10 text-accent',
      size === 'lg' ? 'px-3 py-1.5 text-[14px]' : 'px-2.5 py-1 text-[12px]', className)}>
      <CalendarDays className={size === 'lg' ? 'h-4 w-4 shrink-0' : 'h-3.5 w-3.5 shrink-0'} />
      <span className="truncate">{multi && <b>{t('Day {n}', { n: day })} · </b>}{dateLong(at)} · {time(at)}</span>
    </span>
  )
}

