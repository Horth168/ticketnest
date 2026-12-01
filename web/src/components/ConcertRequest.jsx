// "Can't find your concert?" — customers ask TicketNest to add a concert so they can sell tickets for it.
// The admin group gets a Telegram alert with Approve / Reject; the customer is told within about 2–3 hours.
import { AlertTriangle, CalendarPlus, CheckCircle2, ChevronRight, Clock, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useApp } from '../context/App'
import { useT } from '../i18n'
import { api } from '../lib/api'
import { cls, dateLong, dayRange, fromLocalInput } from '../lib/format'
import { haptic } from '../lib/telegram'
import HumanCheck, { useHuman } from './HumanCheck'
import { ErrorNote, Field, Modal, Poster } from './ui'
import { DateTimePicker } from './Picker'

const EMPTY = { artist_name: '', title: '', venue: '', city: '', country: '', starts_at: '', categories: '', link: '', notes: '' }

export function RequestConcertModal({ open, onClose, onDone, onSell, initialArtist = '' }) {
  const { toast } = useApp()
  const { t } = useT()
  const human = useHuman()
  const [f, setF] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [sent, setSent] = useState(false)
  useEffect(() => { if (open) { setF({ ...EMPTY, artist_name: initialArtist }); setError(null); setSent(false) } }, [open, initialArtist])
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }))
  // concerts already on TicketNest that look like the one being typed: sell there instead of requesting
  const [matches, setMatches] = useState([])
  useEffect(() => {
    if (!open || f.artist_name.trim().length < 2) { setMatches([]); return }
    const id = setTimeout(() => {
      const qs = new URLSearchParams({ artist: f.artist_name.trim(), title: f.title.trim(), starts_at: f.starts_at ? fromLocalInput(f.starts_at) : '' })
      api(`/api/sell/concert-requests/match?${qs}`).then(setMatches).catch(() => setMatches([]))
    }, 350)
    return () => clearTimeout(id)
  }, [open, f.artist_name, f.title, f.starts_at])
  const blocked = !!f.starts_at && matches.length > 0
  const ready = !blocked && f.artist_name.trim() && f.title.trim().length >= 2 && f.venue.trim().length >= 2 && f.city.trim().length >= 2 &&
    f.country.trim().length >= 2 && f.starts_at
  const submit = async () => {
    setBusy(true); setError(null)
    try {
      const body = { ...f, starts_at: fromLocalInput(f.starts_at), link: f.link.trim() }
      await api('/api/sell/concert-requests', { method: 'POST', body, human: await human.token() })
      haptic('success'); setSent(true); onDone?.()
    } catch (e) { setError(e); toast(e.message, 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open={open} onClose={onClose} title={sent ? t('Request sent') : t('Request a concert')}>
      {sent ? (
        <div className="text-center">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-good/10 text-good"><CheckCircle2 className="h-7 w-7" /></span>
          <p className="mt-3 font-semibold">{t('Thanks! Our team will check it.')}</p>
          <p className="mt-1 text-sm leading-relaxed text-muted">{t('Most requests are reviewed within 2–3 hours. You will get a Telegram message and an email when the concert is added, then you can list your tickets.')}</p>
          <button className="btn-primary mt-5 w-full" onClick={onClose}>{t('OK')}</button>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="rounded-xl bg-accent/5 p-3 text-[12.5px] leading-relaxed text-muted">{t('Tell us about the concert you have tickets for. We check that it is a real, announced concert, then add it, usually within 2–3 hours.')}</p>
          <Field label={t('Artist')}><input className="input" value={f.artist_name} onChange={set('artist_name')} placeholder="e.g. SEVENTEEN" maxLength={120} /></Field>
          {matches.length > 0 && <AlreadyListed matches={matches} blocked={blocked} onSell={onSell} />}
          <Field label={t('Concert name')}><input className="input" value={f.title} onChange={set('title')} placeholder="e.g. SEVENTEEN World Tour in Singapore" maxLength={200} /></Field>
          <Field label={t('Date and start time (Cambodia time)')}><DateTimePicker value={f.starts_at} onChange={(v) => setF((s) => ({ ...s, starts_at: v }))} title={t('Date and start time')} /></Field>
          <Field label={t('Venue')}><input className="input" value={f.venue} onChange={set('venue')} placeholder="e.g. National Stadium" maxLength={200} /></Field>
          <div className="grid grid-cols-2 gap-2">
            <Field label={t('City')}><input className="input" value={f.city} onChange={set('city')} placeholder="Singapore" maxLength={100} /></Field>
            <Field label={t('Country')}><input className="input" value={f.country} onChange={set('country')} placeholder="Singapore" maxLength={100} /></Field>
          </div>
          <Field label={t('Ticket types (optional)')} hint={t('Separate with commas, e.g. VIP, CAT 1, Standing')}><input className="input" value={f.categories} onChange={set('categories')} maxLength={300} /></Field>
          <Field label={t('Official link (optional)')} hint={t('The announcement or ticketing page, so we can check it faster')}><input className="input" type="url" inputMode="url" value={f.link} onChange={set('link')} placeholder="https://" maxLength={500} /></Field>
          <Field label={t('Notes (optional)')}><textarea className="input min-h-[70px]" value={f.notes} onChange={set('notes')} maxLength={1000} /></Field>
          <HumanCheck human={human} className="flex justify-center" />
          <ErrorNote error={error} />
          {blocked && <p className="text-center text-[12.5px] font-medium text-warn">{t('This concert is already on TicketNest. Sell your tickets there instead.')}</p>}
          <button className="btn-primary w-full" disabled={!ready || busy} onClick={submit}>{busy ? t('Sending…') : t('Send request')}</button>
        </div>
      )}
    </Modal>
  )
}

function AlreadyListed({ matches, blocked, onSell }) {
  const { t } = useT()
  return (
    <div className={cls('rounded-2xl border p-3', blocked ? 'border-warn/50 bg-warn/10' : 'border-accent/30 bg-accent/5')}>
      <p className="flex items-start gap-2 text-[13px] font-semibold">
        <AlertTriangle className={cls('mt-0.5 h-4 w-4 shrink-0', blocked ? 'text-warn' : 'text-accent')} />
        <span>{blocked ? t('Already on TicketNest, no need to request it') : t('Is it one of these? They are already on TicketNest')}</span>
      </p>
      <div className="mt-2 space-y-2">
        {matches.map((c) => (
          <button key={c.id} type="button" onClick={() => onSell?.(c.slug)}
            className="flex w-full items-center gap-3 rounded-xl bg-surface p-2 text-left shadow-sm transition hover:ring-2 hover:ring-accent/30">
            <div className="h-12 w-16 shrink-0 overflow-hidden rounded-lg"><Poster src={c.poster_url} title={c.title} artist={c.artist} /></div>
            <div className="min-w-0 flex-1">
              <p className="line-clamp-2 text-sm font-semibold leading-snug">{c.title}</p>
              <p className="truncate text-[12px] text-muted">{c.city} · {(({ day, mon }) => `${day} ${mon}`)(dayRange(c))}</p>
            </div>
            <span className="inline-flex shrink-0 items-center gap-0.5 rounded-full bg-accent px-3 py-1.5 text-[12px] font-semibold text-white">{t('Sell here')}<ChevronRight className="h-3.5 w-3.5" /></span>
          </button>
        ))}
      </div>
    </div>
  )
}

const STATUS = {
  pending: [Clock, 'Waiting for review', 'bg-warn/10 text-warn'],
  approved: [CheckCircle2, 'Approved', 'bg-good/10 text-good'],
  rejected: [XCircle, 'Not approved', 'bg-bad/10 text-bad'],
}

/** The customer's own requests, with a "Sell now" button once approved. */
export function MyConcertRequests({ onSell, refresh = 0 }) {
  const { t } = useT()
  const [rows, setRows] = useState([])
  const load = useCallback(() => api('/api/sell/concert-requests').then(setRows).catch(() => setRows([])), [])
  useEffect(() => { load() }, [load, refresh])
  if (!rows.length) return null
  return (
    <div className="mb-5">
      <p className="label">{t('Your concert requests')}</p>
      <div className="space-y-2">
        {rows.slice(0, 5).map((r) => {
          const [Icon, label, tone] = STATUS[r.status] || STATUS.pending
          return (
            <div key={r.id} className="card flex items-center gap-3 p-3">
              <span className={cls('grid h-10 w-10 shrink-0 place-items-center rounded-xl', tone)}><Icon className="h-5 w-5" /></span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold">{r.concert?.title || r.title}</p>
                <p className="truncate text-[12px] text-muted">{r.artist_name} · {r.city} · {dateLong(r.starts_at)}</p>
                <p className={cls('mt-0.5 text-[12px] font-medium', tone.split(' ')[1])}>{t(label)}{r.status === 'pending' ? ` · ${t('usually 2–3 hours')}` : ''}{r.status === 'rejected' && r.admin_note ? ` · ${r.admin_note}` : ''}</p>
              </div>
              {r.status === 'approved' && r.concert && <button className="btn-primary shrink-0 px-3 py-2 text-[13px]" onClick={() => onSell(r.concert.slug)}>{t('Sell now')}</button>}
            </div>
          )
        })}
      </div>
    </div>
  )
}

export function RequestConcertCard({ onClick }) {
  const { t } = useT()
  return (
    <button onClick={onClick} className="card card-hover mt-3 flex w-full items-center gap-4 border-dashed p-4 text-left">
      <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-accent/10 text-accent"><CalendarPlus className="h-6 w-6" /></span>
      <span className="min-w-0">
        <span className="block font-semibold">{t("Can't find your concert?")}</span>
        <span className="block text-sm text-muted">{t('Request it and our team will add it, usually within 2–3 hours.')}</span>
      </span>
    </button>
  )
}
