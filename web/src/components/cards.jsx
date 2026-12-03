import { CalendarDays, Clock, Flame, MapPin } from 'lucide-react'
import { useRef } from 'react'
import { flushSync } from 'react-dom'
import { Link, useNavigate } from 'react-router-dom'
import { useLink } from '../context/App'
import { useT } from '../i18n'
import { cls, dayRange, daysUntil, time, usd, whenLabel } from '../lib/format'
import { prefetchConcert } from '../lib/prefetch'
import { Poster } from './ui'

function tilt(e) {
  if (e.pointerType !== 'mouse') return
  const r = e.currentTarget.getBoundingClientRect()
  const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5
  e.currentTarget.style.setProperty('--ry', `${x * 5}deg`)
  e.currentTarget.style.setProperty('--rx', `${-y * 5}deg`)
}
function untilt(e) { e.currentTarget.style.setProperty('--ry', '0deg'); e.currentTarget.style.setProperty('--rx', '0deg') }

// Open a concert with the View Transitions API: the poster of the tapped card grows into the concert page's
// poster. Browsers without it (or "reduce motion") just follow the link as usual.
function useMorphLink(to, state, slug) {
  const nav = useNavigate()
  const ref = useRef(null)
  const busy = useRef(false)
  const prefetch = () => { prefetchConcert(slug).catch(() => {}) }
  const onClick = async (e) => {
    if (!document.startViewTransition || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey
      || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches || !ref.current) return
    e.preventDefault()
    if (busy.current) return
    busy.current = true
    // wait (briefly) for the concert so the animation lands on the real page, not a loading placeholder
    await Promise.race([prefetchConcert(slug).catch(() => {}), new Promise((r) => setTimeout(r, 450))])
    const el = ref.current
    const done = () => { if (el) el.style.viewTransitionName = ''; document.documentElement.classList.remove('vt'); busy.current = false }
    if (!el) { busy.current = false; nav(to, { state }); return }
    el.style.viewTransitionName = 'concert-poster'
    document.documentElement.classList.add('vt')
    try {
      const vt = document.startViewTransition(() => {
        flushSync(() => nav(to, { state }))
        window.scrollTo({ top: 0, left: 0, behavior: 'instant' })   // the new page must start at the top, or the poster flies off-screen
      })
      vt.finished.finally(done)
    } catch { done(); nav(to, { state }) }
  }
  return [ref, onClick, prefetch]
}

export function ConcertCard({ c, className = '' }) {
  const link = useLink()
  const { t } = useT()
  const to = link(`/concerts/${c.slug}`)
  const [posterRef, morph, prefetch] = useMorphLink(to, { card: { slug: c.slug, title: c.title, poster_url: c.poster_url, artist: c.artist } }, c.slug)
  const d = dayRange(c)
  const soldOut = !c.tickets_available
  const n = daysUntil(c)
  const when = c.status === 'scheduled' || c.status === 'postponed' ? whenLabel(c.status === 'postponed' ? null : n, t) : null
  const few = c.tickets_available > 0 && c.tickets_available <= 5
  return (
    <Link to={to} onClick={morph} onPointerDown={prefetch} onMouseEnter={prefetch} onPointerMove={tilt} onPointerLeave={untilt}
      className={cls('tilt group block overflow-hidden rounded-2xl border border-line bg-surface transition-shadow duration-300 hover:shadow-lift', className)}>
      <div ref={posterRef} className="relative aspect-[4/3] overflow-hidden bg-raised">
        <Poster src={c.poster_url} title={c.title} artist={c.artist?.name}
          className="transition duration-500 group-hover:scale-[1.03]" />
        <div className="absolute left-3 top-3 rounded-xl bg-surface/95 px-2.5 py-1.5 text-center shadow-card backdrop-blur">
          <p className="text-[10px] font-bold tracking-wider text-accent">{d.mon}</p>
          <p className={cls('font-display font-bold leading-none', d.multi ? 'text-[17px]' : 'text-xl')}>{d.day}</p>
        </div>
        {c.status === 'postponed' ? <span className="absolute right-3 top-3 rounded-full bg-warn px-2.5 py-1 text-[11px] font-bold text-white">{t('POSTPONED')}</span>
          : few && <span className="absolute right-3 top-3 flex items-center gap-1 rounded-full bg-[#FF5A3C] px-2.5 py-1 text-[11px] font-bold text-white shadow-card"><Flame className="h-3.5 w-3.5" />{t('Only {n} left', { n: c.tickets_available })}</span>}
        {when && <span className={cls('absolute bottom-3 left-3 flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-bold shadow-card backdrop-blur',
          n <= 7 ? 'holo-bg text-white' : 'bg-black/60 text-white')}><Clock className="h-3.5 w-3.5" />{when}</span>}
      </div>
      <div className="p-4">
        <p className="eyebrow">{c.artist?.name}</p>
        <h3 className="mt-1 line-clamp-2 text-[17px] font-semibold leading-snug">{c.title}</h3>
        <p className="mt-2 flex items-center gap-1.5 text-[13px] text-muted"><MapPin className="h-3.5 w-3.5" />{c.venue} · {c.city}</p>
        <div className="mt-3 flex items-center justify-between border-t border-line pt-3">
          <span className="flex items-center gap-1.5 text-[13px] text-muted"><CalendarDays className="h-3.5 w-3.5" />{d.multi ? `${d.dow} · ${t('{n} days', { n: d.count })}` : `${d.dow} · ${time(c.starts_at)}`}</span>
          {soldOut
            ? <span className="text-[13px] font-bold tracking-wide text-muted">{t('SOLD OUT')}</span>
            : <span className="text-[13px]"><span className="text-muted">{t('from')} </span><b className="text-[15px]">{usd(c.from_price_cents)}</b></span>}
        </div>
      </div>
    </Link>
  )
}

export const isLogo = (url) => (url || '').startsWith('/artists/')

export function ArtistImage({ a, className = '' }) {
  const initials = a.name.replace(/[^A-Za-z0-9 ]/g, '').split(' ').map((w) => w[0]).join('').slice(0, 2)
  if (!a.image_url) return <span className={cls('font-display text-2xl font-bold text-muted', className)}>{initials || a.name.slice(0, 2)}</span>
  return isLogo(a.image_url)
    ? <img src={a.image_url} alt={a.name} loading="lazy" className={cls('h-full w-full object-contain p-[18%] transition duration-500 group-hover:scale-105', className)} />
    : <img src={a.image_url} alt={a.name} loading="lazy" className={cls('h-full w-full object-cover transition duration-500 group-hover:scale-105', className)} />
}

export function ArtistTile({ a }) {
  const link = useLink()
  return (
    <Link to={link(`/artists/${a.slug}`)} className="group flex w-[112px] shrink-0 flex-col items-center gap-2.5 text-center">
      <div className={cls('grid h-[96px] w-[96px] place-items-center overflow-hidden rounded-full border border-line ring-accent/0 transition-all duration-300 group-hover:-translate-y-1 group-hover:shadow-lift group-hover:ring-4 group-hover:ring-accent/25',
        isLogo(a.image_url) ? 'bg-white' : 'bg-raised')}>
        <ArtistImage a={a} />
      </div>
      <span className="line-clamp-1 text-[13px] font-semibold transition group-hover:text-accent">{a.name}</span>
    </Link>
  )
}

export function SkeletonCards({ n = 4 }) {
  return Array.from({ length: n }, (_, i) => (
    <div key={i} className="overflow-hidden rounded-2xl border border-line bg-surface">
      <div className="skeleton aspect-[4/3] rounded-none" />
      <div className="space-y-2 p-4"><div className="skeleton h-3 w-1/3" /><div className="skeleton h-4 w-4/5" /><div className="skeleton h-3 w-1/2" /></div>
    </div>
  ))
}
