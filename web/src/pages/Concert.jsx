import { Armchair, ArrowDown, ArrowRight, BadgeCheck, Bell, BellRing, CalendarCheck2, CalendarDays, CalendarX2, Clock, Eye, Flame, Info, MapPin, Maximize2, MessageCircle, Minus, Plus, ShieldCheck, Ticket, TrendingDown, TrendingUp, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArtistImage, ConcertCard, isLogo } from '../components/cards'
import { Reveal } from '../components/Motion'
import { useT } from '../i18n'
import SeatMap, { CAT_COLORS } from '../components/SeatMap'
import { GuaranteeNote } from '../components/Protection'
import { concertJsonLd, usePageMeta } from '../lib/seo'
import { Badge, Empty, Poster, ShowDate, Skeleton } from '../components/ui'
import { FollowButton, ShareButton } from '../components/Share'
import { useApp, useLink } from '../context/App'
import { api, apiUrl } from '../lib/api'
import { cls, concertDays, dateLong, daysUntil, pct, time, TICKET_TYPES, usd, whenLabel } from '../lib/format'

export default function Concert() {
  const { slug } = useParams()
  const [c, setC] = useState(null)
  const [error, setError] = useState(null)
  const [cat, setCat] = useState(null)
  const [zoom, setZoom] = useState(false)
  const [day, setDay] = useState(null)
  const link = useLink()
  const { t } = useT()
  useEffect(() => { setC(null); api(`/api/concerts/${slug}`).then(setC).catch(setError) }, [slug])
  usePageMeta(c && !c.preview ? {
    title: `${c.title} tickets · ${c.city}`,
    description: `${c.artist.name} live at ${c.venue}, ${c.city} on ${dateLong(c.starts_at)}. ${c.tickets_available ? `${c.tickets_available} verified resale tickets` : 'Get notified when tickets appear'} on TicketNest, paid with KHQR.`,
    image: c.poster_url, data: concertJsonLd(c),
  } : {})
  if (error) return <div className="page pt-10"><Empty icon={Ticket} title={t('Concert not found')}>{t('It may have been removed or the link is wrong.')}</Empty></div>
  if (!c) return <ConcertSkeleton />
  const days = concertDays(c)
  const when = !c.ended && !c.cancelled && c.status === 'scheduled' ? whenLabel(daysUntil(c), t) : null
  const over = c.ended || c.cancelled          // nothing to buy: show a clear "ended" screen instead of ticket lists
  const past = (d) => new Date(d) < Date.now()
  const sameDay = (a, b) => Math.abs(new Date(a) - new Date(b)) < 60000
  const listings = c.listings.filter((l) => (!cat || l.category_id === cat) && (!day || sameDay(l.event_at || c.starts_at, day)))
  const colorOf = (id) => CAT_COLORS[Math.max(0, c.categories.findIndex((k) => k.id === id)) % CAT_COLORS.length]
  const pick = (id) => {
    setCat(id)
    if (id && window.innerWidth < 1024) setTimeout(() => document.getElementById('tickets-list')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 150)
  }
  return (
    <div>
      {c.preview && (
        <div className="border-b border-warn/30 bg-warn/10">
          <p className="page flex items-center gap-2 py-2.5 text-[13px] font-semibold text-warn"><Eye className="h-4 w-4 shrink-0" />
            {c.is_demo ? t('Demo concert: only staff can see this page and tickets cannot be bought.') : t('Preview: this concert is unpublished, customers cannot see it yet.')}</p>
        </div>
      )}
      <div className="relative overflow-hidden border-b border-line bg-surface">
        <div className="page grid gap-8 py-8 md:grid-cols-[minmax(0,420px)_1fr] md:py-12">
          <button type="button" disabled={!c.poster_url} onClick={() => setZoom(true)} aria-label={t('View full poster')}
            className="group relative block aspect-[4/3] w-full overflow-hidden rounded-3xl border border-line text-left shadow-lift">
            <Poster src={c.poster_url} title={c.title} artist={c.artist.name} />
            {c.poster_url && <span className="absolute bottom-3 right-3 grid h-9 w-9 place-items-center rounded-full bg-black/55 text-white backdrop-blur transition group-hover:scale-110"><Maximize2 className="h-4 w-4" /></span>}
          </button>
          {zoom && <PosterViewer src={c.poster_url} title={c.title} onClose={() => setZoom(false)} />}
          <div className="flex flex-col justify-center">
            <div className="flex flex-wrap items-center gap-2.5">
              <Link to={link(`/artists/${c.artist.slug}`)} className="eyebrow hover:text-accent">{c.artist.name}</Link>
              {!c.preview && <FollowButton artist={c.artist} compact />}
            </div>
            <h1 className="mt-2 text-[34px] font-bold leading-tight sm:text-[44px]">{c.title}</h1>
            <div className="mt-5 grid gap-3 text-[15px] sm:grid-cols-2">
              {days.length > 1 ? (
                <div className="flex items-start gap-2.5 sm:col-span-2"><CalendarDays className="mt-0.5 h-5 w-5 shrink-0 text-muted" />
                  <div>{days.map((d, i) => <p key={d}><span className="text-muted">{t('Day {n}', { n: i + 1 })} · </span>{dateLong(d)} · {time(d)}</p>)}
                    {c.doors_open && <p className="text-[13px] text-muted">{t('doors')} {c.doors_open}</p>}</div>
                </div>
              ) : <>
                <p className="flex items-center gap-2.5"><CalendarDays className="h-5 w-5 text-muted" />{dateLong(c.starts_at)}</p>
                <p className="flex items-center gap-2.5"><Clock className="h-5 w-5 text-muted" />{time(c.starts_at)}{c.doors_open && ` · ${t('doors')} ${c.doors_open}`}</p>
              </>}
              <p className="flex items-center gap-2.5 sm:col-span-2"><MapPin className="h-5 w-5 text-muted" />{c.venue}, {c.city}, {c.country}</p>
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              {when && <Badge tone="accent"><Clock className="h-3.5 w-3.5" />{when}</Badge>}
              {c.status === 'postponed' && <Badge tone="warn">{t('Postponed — date to be confirmed')}</Badge>}
              {c.ended && <Badge>{t('Concert ended')}</Badge>}
              {c.cancelled && <Badge tone="bad">{t('Cancelled')}</Badge>}
              {!c.on_sale && !over && <Badge>{t('Sales closed')}</Badge>}
              {c.sold_out && <Badge tone="bad">{t('SOLD OUT')}</Badge>}
              {c.on_sale && !c.sold_out && <Badge tone="good">{t('{n} tickets available', { n: c.tickets_available })}</Badge>}
              {c.on_sale && c.sold_week >= 2 && <Badge tone="warn"><Flame className="h-3.5 w-3.5" />{t('{n} sold this week', { n: c.sold_week })}</Badge>}
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              {!over && <NotifyButton c={c} />}
              {!c.preview && <ShareButton url={new URL(apiUrl(`/s/c/${c.slug}`), window.location.origin).href} title={c.title} />}
            </div>
          </div>
        </div>
      </div>

      <div className="page mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0">
          {over && <EndedPanel c={c} last={days[days.length - 1]} />}
          {!over && <>
          {c.seat_layout && c.categories.length > 0 && (
            <section className="card mb-10 overflow-hidden">
              <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-4">
                <div><h2 className="text-xl font-bold">{t('Seat map')}</h2><p className="text-[13px] text-muted">{t('Tap a colour to see where the seats are and the tickets for it.')}</p></div>
                {cat && <button className="chip shrink-0" onClick={() => setCat(null)}>{t('Show all')}</button>}
              </div>
              <div className="grid gap-4 p-4 sm:p-5 md:grid-cols-[minmax(0,1fr)_220px] md:items-center">
                <SeatMap layout={c.seat_layout} categories={c.categories} selected={cat} onSelect={pick} className="mx-auto w-full max-w-[520px]" />
                <div className="grid grid-cols-2 gap-2 md:grid-cols-1">
                  {c.categories.map((k, i) => (
                    <button key={k.id} onClick={() => pick(cat === k.id ? null : k.id)}
                      className={cls('flex items-center gap-2.5 rounded-xl border px-3 py-2 text-left transition', cat === k.id ? 'border-ink bg-raised shadow-card' : 'border-line hover:bg-raised', cat && cat !== k.id && 'opacity-55')}>
                      <span className="h-3.5 w-3.5 shrink-0 rounded-full" style={{ background: CAT_COLORS[i % CAT_COLORS.length] }} />
                      <span className="min-w-0 flex-1"><span className="block truncate text-[13px] font-semibold">{k.name}</span>
                        <span className="block text-[12px] text-muted">{k.available ? `${t('from')} ${usd(k.from_price_cents)}` : t('Sold out')}</span></span>
                    </button>
                  ))}
                </div>
              </div>
            </section>
          )}
          <h2 id="tickets-list" className="scroll-mt-24 text-2xl font-bold">{t('Tickets')}</h2>
          {days.length > 1 && (
            <div className="no-scrollbar -mx-4 mt-4 flex gap-2 overflow-x-auto px-4" role="group" aria-label={t('Show day')}>
              <button onClick={() => setDay(null)} className={cls('chip', !day && '!border-accent bg-accent !text-white')}>{t('All days')}</button>
              {days.map((d, i) => (
                <button key={d} onClick={() => setDay(d)} className={cls('chip', day && sameDay(day, d) && '!border-accent bg-accent !text-white', past(d) && 'opacity-60')}>
                  {t('Day {n}', { n: i + 1 })} · {dateLong(d).replace(/,? \d{4}$/, '')}{past(d) && <span className="text-[11px] font-semibold uppercase">· {t('Ended')}</span>}
                </button>
              ))}
            </div>
          )}
          {c.categories.length > 0 && (
            <div className="no-scrollbar -mx-4 mt-4 flex gap-2 overflow-x-auto px-4">
              <button onClick={() => setCat(null)} className={cls('chip', !cat && '!border-ink bg-ink !text-bg')}>{t('All')}</button>
              {c.categories.map((k) => (
                <button key={k.id} onClick={() => setCat(k.id)} className={cls('chip', cat === k.id && '!border-ink bg-ink !text-bg')}>
                  {k.name}<span className={cat === k.id ? 'text-bg/70' : 'text-muted'}>{k.available ? `${t('from')} ${usd(k.from_price_cents)}` : t('Sold out')}</span>
                </button>
              ))}
            </div>
          )}
          <div className="mt-5 space-y-3">
            {listings.length ? listings.map((l, i) => <Reveal key={l.id} delay={i * 60}><ListingRow l={l} color={c.seat_layout ? colorOf(l.category_id) : null} preview={c.preview} /></Reveal>)
              : <Empty icon={Ticket} title={c.on_sale ? t('SOLD OUT') : t('Sales closed')} action={c.on_sale && !(day && past(day)) ? <NotifyButton c={c} /> : null}>
                  {day && past(day) ? t('This show day has already taken place, so its tickets are no longer on sale.')
                    : c.on_sale ? t('No tickets are available in this category right now. New listings appear here as soon as they are approved.') : t('This concert is no longer on sale.')}
                </Empty>}
          </div>
          </>}
          {c.description && <><h2 className="mt-12 text-2xl font-bold">{t('About this concert')}</h2><p className="mt-3 whitespace-pre-line leading-relaxed text-muted">{c.description}</p></>}
        </div>
        <aside className="space-y-4">
          <GuaranteeNote />
          <DeliveryInfo c={c} />
          <div className="card p-5">
            <p className="flex items-center gap-2 font-semibold"><ShieldCheck className="h-5 w-5 text-good" />{t('Reviewed listings')}</p>
            <p className="mt-2 text-sm leading-relaxed text-muted">{t("Our team checks each seller's ticket proof and purchase receipt before the listing goes on sale. TicketNest is an independent resale marketplace.")} <Link className="text-accent hover:underline" to={link('/policies/authenticity')}>{t('Authenticity policy')}</Link></p>
          </div>
        </aside>
      </div>
      {!over && c.on_sale && !c.sold_out && !c.preview && <BuyBar c={c} />}
    </div>
  )
}

// Stays at the bottom of the screen until the ticket list is in view: lowest price and a jump to the tickets.
function BuyBar({ c }) {
  const { t } = useT()
  const [show, setShow] = useState(false)
  useEffect(() => {
    let raf = 0
    const check = () => {
      raf = 0
      const list = document.getElementById('tickets-list')
      if (!list) return
      setShow(window.scrollY > 260 && list.getBoundingClientRect().top > window.innerHeight * 0.75)
    }
    const on = () => { if (!raf) raf = requestAnimationFrame(check) }
    check()
    window.addEventListener('scroll', on, { passive: true })
    window.addEventListener('resize', on)
    return () => { window.removeEventListener('scroll', on); window.removeEventListener('resize', on); cancelAnimationFrame(raf) }
  }, [])
  const go = () => document.getElementById('tickets-list')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  // rendered into <body>: inside the animated page wrapper "fixed" would scroll away with the page
  return createPortal(
    <div aria-hidden={!show} className={cls('fixed z-[75] transition-all duration-300',
      'bottom-[calc(80px+var(--tab-safe))] left-3 right-[84px] lg:bottom-[calc(20px+var(--safe-bottom))] lg:left-1/2 lg:right-auto lg:w-[520px] lg:-translate-x-1/2',
      show ? 'translate-y-0 opacity-100' : 'pointer-events-none translate-y-4 opacity-0')}>
      <div className="flex h-14 items-center gap-3 rounded-full border border-line bg-surface/95 pl-5 pr-1.5 shadow-lift backdrop-blur-xl">
        <div className="min-w-0 flex-1 leading-tight">
          <p className="truncate text-[12px] text-muted">{t('{n} tickets available', { n: c.tickets_available })}</p>
          <p className="truncate text-[15px]"><span className="text-muted">{t('from')} </span><b className="tabular-nums">{usd(c.from_price_cents)}</b></p>
        </div>
        <button tabIndex={show ? 0 : -1} onClick={go} className="holo-bg flex h-11 shrink-0 items-center gap-1.5 rounded-full px-5 text-[14px] font-bold text-white active:scale-95">
          {t('See tickets')}<ArrowDown className="h-4 w-4" /></button>
      </div>
    </div>,
    document.body,
  )
}

function ConcertSkeleton() {
  return (
    <div aria-busy="true">
      <div className="border-b border-line bg-surface">
        <div className="page grid gap-8 py-8 md:grid-cols-[minmax(0,420px)_1fr] md:py-12">
          <Skeleton className="aspect-[4/3] w-full !rounded-3xl" />
          <div className="flex flex-col justify-center gap-3">
            <Skeleton className="h-3 w-24" /><Skeleton className="h-9 w-4/5" /><Skeleton className="h-9 w-3/5" />
            <Skeleton className="mt-3 h-4 w-1/2" /><Skeleton className="h-4 w-2/5" />
            <div className="mt-4 flex gap-2"><Skeleton className="h-11 w-32 !rounded-full" /><Skeleton className="h-11 w-24 !rounded-full" /></div>
          </div>
        </div>
      </div>
      <div className="page mt-10 space-y-3">
        <Skeleton className="h-7 w-32" />
        {[0, 1, 2].map((i) => <Skeleton key={i} className="h-40 w-full !rounded-[22px]" />)}
      </div>
    </div>
  )
}

function EndedPanel({ c, last }) {
  const { t } = useT()
  const link = useLink()
  const Icon = c.cancelled ? CalendarX2 : CalendarCheck2
  return (
    <section className="card overflow-hidden">
      <div className={cls('flex items-start gap-4 p-5 sm:p-6', c.cancelled ? 'bg-bad/5' : 'bg-accent/5')}>
        <span className={cls('grid h-12 w-12 shrink-0 place-items-center rounded-2xl', c.cancelled ? 'bg-bad/10 text-bad' : 'bg-accent/10 text-accent')}><Icon className="h-6 w-6" /></span>
        <div className="min-w-0">
          <h2 className="text-xl font-bold">{c.cancelled ? t('This concert was cancelled') : t('This concert has ended')}</h2>
          <p className="mt-1 text-[14px] leading-relaxed text-muted">
            {c.cancelled ? t('Tickets are no longer on sale. If you bought a ticket on TicketNest, our team will contact you about your refund.')
              : t('It took place on {date} at {venue}. Tickets are no longer on sale.', { date: dateLong(last), venue: c.venue })}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 border-t border-line p-4 sm:px-6">
        <Link to={link(`/artists/${c.artist.slug}`)} className="btn-primary">{t('More {name} concerts', { name: c.artist.name })}<ArrowRight className="h-4 w-4" /></Link>
        <Link to={link('/concerts')} className="btn-ghost">{t('See upcoming concerts')}</Link>
        <Link to={link('/tickets')} className="btn-ghost">{t('My tickets')}</Link>
      </div>
    </section>
  )
}

function DeliveryInfo({ c }) {
  const { settings } = useApp()
  const { t } = useT()
  const tg = settings?.telegram?.delivery_username
  return (
    <div className="card p-5">
      <p className="flex items-center gap-2 font-semibold"><MessageCircle className="h-5 w-5 text-accent" />{t('Ticket delivery')}</p>
      <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-muted">
        {c.delivery_info || t('After your payment is verified, our team contacts you on Telegram and sends your ticket manually. Make sure your Telegram username is correct at checkout.')}
      </p>
      {tg && <a href={`https://t.me/${tg}`} target="_blank" rel="noreferrer" className="mt-3 inline-block text-sm font-semibold text-accent hover:underline">@{tg}</a>}
    </div>
  )
}

function NotifyButton({ c }) {
  const { user, toast } = useApp()
  const { t } = useT()
  const nav = useNavigate()
  const link = useLink()
  const [s, setS] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { api(`/api/concerts/${c.slug}/alert`).then(setS).catch(() => {}) }, [c.slug, user])
  if (c.preview) return null
  const toggle = async () => {
    if (!user) return nav(link(`/login?next=${encodeURIComponent(`/concerts/${c.slug}`)}`))
    setBusy(true)
    try {
      const r = await api(`/api/concerts/${c.slug}/alert`, { method: s?.subscribed ? 'DELETE' : 'POST' })
      setS({ ...s, subscribed: r.subscribed })
      toast(r.subscribed ? (r.telegram ? t("We'll message you on Telegram and email when new tickets go on sale.") : t("We'll email you when new tickets go on sale. Connect Telegram in your profile to get messages there too."))
        : t('Alerts turned off'))
    } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  const on = s?.subscribed
  return (
    <button onClick={toggle} disabled={busy} aria-pressed={!!on}
      className={cls('btn h-11', on ? 'border border-accent/40 bg-accent/10 text-accent' : 'btn-holo')}>
      {on ? <BellRing className="h-4 w-4" /> : <Bell className="h-4 w-4" />}
      {on ? t('Notifying you') : t('Notify me')}
    </button>
  )
}

export function ListingRow({ l, color = null, preview = false }) {
  const nav = useNavigate()
  const link = useLink()
  const { settings } = useApp()
  const { t } = useT()
  const [qty, setQty] = useState(1)
  const reserved = l.status === 'reserved' || l.available === 0
  const max = Math.min(10, l.available)
  const tone = color || 'rgb(var(--accent))'
  const chip = 'inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11.5px] font-semibold'
  return (
    <div className={cls('group relative overflow-hidden rounded-[22px] border border-line bg-surface shadow-card transition duration-300 hover:-translate-y-0.5 hover:shadow-lift', reserved && 'opacity-70')}>
      {/* category colour strip */}
      <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: `linear-gradient(180deg, ${tone}, ${tone}66)` }} />
      <div className="py-4 pl-5 pr-4 sm:pl-6">
        <div className="flex items-start justify-between gap-3">
          <ShowDate at={l.event_at} day={l.show_day} days={l.show_days} />
          {l.available > 0 && l.available <= 2 && !reserved && <span className="shrink-0 rounded-full bg-warn/10 px-2 py-1 text-[11px] font-bold text-warn">{t('{n} left', { n: l.available })}</span>}
        </div>
        <div className="mt-3 flex items-center gap-2.5">
          <span className="h-3 w-3 shrink-0 rounded-full ring-4" style={{ background: tone, '--tw-ring-color': `${color || 'rgb(var(--accent) / 1)'}33` }} />
          <h3 className="min-w-0 truncate font-display text-[20px] font-bold leading-tight">{l.category}</h3>
        </div>
        {l.seat_info && <p className="mt-1.5 flex items-start gap-1.5 text-[13.5px] text-ink/80"><Armchair className="mt-0.5 h-4 w-4 shrink-0 text-muted" /><span className="min-w-0">{l.seat_info}</span></p>}
        <div className="mt-3 flex flex-wrap gap-1.5">
          <span className={cls(chip, 'bg-raised text-muted')}><Ticket className="h-3.5 w-3.5" />{t(TICKET_TYPES[l.ticket_type])}</span>
          <span className={cls(chip, 'bg-good/10 text-good')}><ShieldCheck className="h-3.5 w-3.5" />{t(l.seller_label)}</span>
          {l.seller_sales > 0 && <span className={cls(chip, 'bg-good/10 text-good')}><BadgeCheck className="h-3.5 w-3.5" />{t('{n} sold', { n: l.seller_sales })}</span>}
        </div>
        <PriceCompare l={l} />
        {l.notes && <p className="mt-2.5 line-clamp-2 text-[13px] leading-relaxed text-muted">{l.notes}</p>}
      </div>

      {/* perforated tear line, like a real ticket stub */}
      <div className="relative h-0">
        <span className="absolute -left-3 -top-3 h-6 w-6 rounded-full border border-line bg-bg" />
        <span className="absolute -right-3 -top-3 h-6 w-6 rounded-full border border-line bg-bg" />
        <span className="absolute inset-x-5 top-0 border-t-2 border-dashed border-line" />
      </div>

      <div className="flex items-center justify-between gap-3 py-3.5 pl-5 pr-4 sm:pl-6">
        <div className="min-w-0">
          <p className="font-display text-[26px] font-bold leading-none tabular-nums">{usd(l.buyer_price_cents)}</p>
          {reserved ? <p className="mt-1 text-[11.5px] text-muted">{t('On hold — check back soon')}</p>
            : <p className="mt-1 text-[11.5px] leading-tight text-muted">{t('per ticket')}<br />{t('incl. {pct} fee', { pct: pct(settings?.fees?.buyer_markup_bps ?? 1500) })}</p>}
        </div>
        {!reserved && (
          <div className="flex shrink-0 items-center gap-2">
            {max > 1 && (
              <div className="flex h-11 items-center rounded-full border border-line bg-raised">
                <button className="grid h-11 w-9 place-items-center text-muted transition active:scale-90 disabled:opacity-30" disabled={qty <= 1} onClick={() => setQty(qty - 1)} aria-label={t('Fewer')}><Minus className="h-4 w-4" /></button>
                <span className="w-5 text-center text-[15px] font-bold tabular-nums">{qty}</span>
                <button className="grid h-11 w-9 place-items-center text-muted transition active:scale-90 disabled:opacity-30" disabled={qty >= max} onClick={() => setQty(qty + 1)} aria-label={t('More')}><Plus className="h-4 w-4" /></button>
              </div>
            )}
            {preview
              ? <span className="rounded-full border border-line px-4 py-2.5 text-[13px] font-semibold text-muted">{t('Demo only')}</span>
              : <button className="holo-bg h-11 rounded-full px-6 text-[15px] font-bold text-white shadow-[0_10px_24px_-8px_rgba(214,90,200,.7)] transition hover:brightness-110 active:scale-95" onClick={() => nav(link(`/checkout/${l.id}?qty=${qty}`))}>{t('Buy')}</button>}
          </div>
        )}
      </div>
    </div>
  )
}

// How the seller's price compares with what the ticket originally cost (our fee is shown separately, under the price).
function PriceCompare({ l }) {
  const { t } = useT()
  if (!l.original_price_cents) return null
  const diff = Math.round(((l.price_cents - l.original_price_cents) / l.original_price_cents) * 100)
  const [Icon, tone, text] = diff < 0 ? [TrendingDown, 'text-good', t('{n}% below original', { n: -diff })]
    : diff === 0 ? [BadgeCheck, 'text-good', t('Same as original price')]
    : [TrendingUp, diff > 30 ? 'text-warn' : 'text-muted', t('{n}% above original', { n: diff })]
  return (
    <p className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12.5px]">
      <span className="text-muted">{t('Original price')} <span className="line-through decoration-muted/60">{usd(l.original_price_cents)}</span></span>
      <span className={cls('inline-flex items-center gap-1 font-semibold', tone)}><Icon className="h-3.5 w-3.5" />{text}</span>
    </p>
  )
}

export function Artist() {
  const { slug } = useParams()
  const { t } = useT()
  const [a, setA] = useState(null)
  useEffect(() => { api(`/api/artists/${slug}`).then(setA).catch(() => setA(false)) }, [slug])
  usePageMeta(a ? { title: `${a.name} concert tickets`, description: `Buy and sell ${a.name} concert tickets safely on TicketNest. Verified listings, KHQR payment, delivery through Telegram.`, image: a.image_url } : {})
  if (a === false) return <div className="page pt-10"><Empty title={t('Artist not found')} /></div>
  if (!a) return (
    <div className="page pt-10" aria-busy="true">
      <div className="flex items-center gap-6"><Skeleton className="h-28 w-28 !rounded-full" /><div className="flex-1 space-y-3"><Skeleton className="h-3 w-24" /><Skeleton className="h-9 w-1/2" /></div></div>
      <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="aspect-[4/3] w-full !rounded-2xl" />)}</div>
    </div>
  )
  return (
    <div className="page pt-10">
      <div className="flex flex-col items-start gap-6 sm:flex-row sm:items-center">
        <div className={cls('pop grid h-28 w-28 place-items-center overflow-hidden rounded-full border border-line shadow-card', isLogo(a.image_url) ? 'bg-white' : 'bg-raised')}>
          <ArtistImage a={a} />
        </div>
        <div>
          <p className="eyebrow">{a.genre}{a.agency && ` · ${a.agency}`}</p>
          <h1 className="mt-1 text-4xl font-bold">{a.name}</h1>
          {a.bio && <p className="mt-2 max-w-2xl text-muted">{a.bio}</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            <FollowButton artist={a} />
            <ShareButton url={`${window.location.origin}/artists/${a.slug}`} title={`${a.name} concert tickets`} />
          </div>
        </div>
      </div>
      <h2 className="mt-12 text-2xl font-bold">{t('Upcoming concerts')}</h2>
      <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {a.concerts.length ? a.concerts.map((c) => <ConcertCard key={c.id} c={c} />)
          : <div className="sm:col-span-2 lg:col-span-3"><Empty icon={Info} title={t('No upcoming dates')} action={<FollowButton artist={a} />}>{t("Follow {name} and we'll tell you as soon as a new concert is added.", { name: a.name })}</Empty></div>}
      </div>
    </div>
  )
}

function PosterViewer({ src, title, onClose }) {
  const { t } = useT()
  useEffect(() => {
    const k = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', k)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { window.removeEventListener('keydown', k); document.body.style.overflow = prev }
  }, [onClose])
  return createPortal(
    <div role="dialog" aria-modal="true" aria-label={title} onClick={onClose} className="fixed inset-0 z-[130] flex items-center justify-center bg-black/95 p-3" style={{ animation: 'fade-in .18s ease' }}>
      <button onClick={onClose} aria-label={t('Close')} className="absolute right-4 top-[calc(var(--safe-top)+12px)] grid h-10 w-10 place-items-center rounded-full bg-white/10 text-white"><X className="h-5 w-5" /></button>
      <img src={src} alt={title} className="max-h-[calc(100dvh-var(--safe-top)-var(--safe-bottom)-90px)] max-w-full rounded-xl object-contain" onClick={(e) => e.stopPropagation()} />
    </div>,
    document.body,
  )
}

