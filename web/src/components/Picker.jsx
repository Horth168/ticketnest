// App-style replacements for the browser's own <select> and date/time boxes, which look different on every
// phone and computer. Phones get a bottom sheet with big touch rows; computers get a popover under the field.
//
//   <Select value={v} onChange={setV} options={[['ABA', 'ABA'], ['Wing', 'Wing']]} placeholder="Choose…" />
//   <DateTimePicker value="2027-01-16T19:00" onChange={setV} />          (datetime-local style string)
//   <DateTimePicker mode="date" value="2027-01-16" onChange={setV} />
import { Calendar, Check, ChevronDown, ChevronLeft, ChevronRight, Search, X } from 'lucide-react'
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useT } from '../i18n'
import { cls } from '../lib/format'
import { haptic } from '../lib/telegram'

const isPhone = () => typeof window !== 'undefined' && window.matchMedia('(max-width: 639px)').matches

/** A floating panel: bottom sheet on phones, popover anchored to the field on larger screens. */
function Panel({ anchor, open, onClose, title, children, width = 320 }) {
  const [pos, setPos] = useState(null)
  const phone = isPhone()
  useLayoutEffect(() => {
    if (!open || phone || !anchor.current) return
    const place = () => {
      const r = anchor.current.getBoundingClientRect()
      const w = Math.max(width, r.width)
      const left = Math.min(Math.max(8, r.left), window.innerWidth - w - 8)
      const below = window.innerHeight - r.bottom
      const up = below < 340 && r.top > below
      setPos({ left, width: w, ...(up ? { bottom: window.innerHeight - r.top + 6 } : { top: r.bottom + 6 }), maxHeight: Math.max(220, (up ? r.top : below) - 16) })
    }
    place()
    window.addEventListener('resize', place)
    window.addEventListener('scroll', place, true)
    return () => { window.removeEventListener('resize', place); window.removeEventListener('scroll', place, true) }
  }, [open, phone, anchor, width])
  useEffect(() => {
    if (!open) return
    const k = (e) => e.key === 'Escape' && (e.stopPropagation(), onClose())
    window.addEventListener('keydown', k, true)
    return () => window.removeEventListener('keydown', k, true)
  }, [open, onClose])
  if (!open) return null
  if (phone) {
    return createPortal(
      <div className="fixed inset-0 z-[150] flex items-end" role="dialog" aria-modal="true" aria-label={title}>
        <button type="button" aria-label="Close" className="absolute inset-0 bg-black/50 backdrop-blur-[2px]" style={{ animation: 'fade-in .15s ease' }} onClick={onClose} />
        <div className="relative flex max-h-[82dvh] w-full flex-col rounded-t-[28px] border-t border-line bg-surface pb-[calc(var(--safe-bottom)+8px)] shadow-lift" style={{ animation: 'sheet-up .22s cubic-bezier(.2,.8,.2,1)' }}>
          <div className="mx-auto mt-2.5 h-1.5 w-10 shrink-0 rounded-full bg-line" />
          <div className="flex shrink-0 items-center justify-between px-5 pb-2 pt-3">
            <p className="text-[17px] font-semibold">{title}</p>
            <button type="button" onClick={onClose} aria-label="Close" className="grid h-9 w-9 place-items-center rounded-full bg-raised text-muted transition active:scale-90"><X className="h-4 w-4" /></button>
          </div>
          {children}
        </div>
      </div>, document.body)
  }
  return createPortal(
    <div className="fixed inset-0 z-[150]" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
      {pos && (
        <div role="dialog" aria-label={title} className="fixed flex flex-col overflow-hidden rounded-2xl border border-line bg-surface shadow-lift"
          style={{ ...pos, animation: 'fade-in .12s ease' }}>
          {children}
        </div>
      )}
    </div>, document.body)
}

const norm = (options) => options.map((o) => (Array.isArray(o) ? { value: o[0], label: o[1], hint: o[2] } : typeof o === 'object' ? o : { value: o, label: String(o) }))

/** App-style dropdown. options: [[value, label, hint?]] | [{value, label, hint}] | ['A', 'B']. onChange gets the value. */
export function Select({ value, onChange, options, placeholder, title, searchable, className = '', size = 'md', disabled, 'aria-label': ariaLabel }) {
  const { t } = useT()
  const opts = useMemo(() => norm(options || []), [options])
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [active, setActive] = useState(0)
  const btn = useRef(null)
  const list = useRef(null)
  const cur = opts.find((o) => String(o.value) === String(value ?? ''))
  const search = searchable ?? opts.length > 8
  const shown = q ? opts.filter((o) => `${o.label} ${o.hint || ''}`.toLowerCase().includes(q.toLowerCase())) : opts
  useEffect(() => {
    if (!open) { setQ(''); return }
    setActive(Math.max(0, opts.findIndex((o) => String(o.value) === String(value ?? ''))))
    setTimeout(() => list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'center' }), 30)
  }, [open]) // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (o) => { haptic('light'); onChange(o.value); setOpen(false); btn.current?.focus() }
  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(shown.length - 1, a + 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(0, a - 1)) }
    else if (e.key === 'Enter' && shown[active]) { e.preventDefault(); pick(shown[active]) }
  }
  useEffect(() => { list.current?.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: 'nearest' }) }, [active])
  return (
    <>
      <button ref={btn} type="button" disabled={disabled} onClick={() => setOpen(true)} aria-haspopup="listbox" aria-expanded={open} aria-label={ariaLabel}
        onKeyDown={(e) => { if (['ArrowDown', 'ArrowUp'].includes(e.key)) { e.preventDefault(); setOpen(true) } }}
        className={cls('input flex items-center justify-between gap-2 text-left transition disabled:opacity-50', open && 'border-accent ring-4 ring-accent/15', size === 'sm' && 'h-9 py-1.5 text-[13px]', className)}>
        <span className={cls('min-w-0 truncate', !cur && 'text-muted')}>{cur ? cur.label : (placeholder ?? t('Choose…'))}</span>
        <ChevronDown className={cls('h-4 w-4 shrink-0 text-muted transition-transform', open && 'rotate-180')} />
      </button>
      <Panel anchor={btn} open={open} onClose={() => setOpen(false)} title={title || ariaLabel || placeholder || t('Choose')}>
        {search && (
          <div className="shrink-0 border-b border-line p-2.5">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
              <input autoFocus={!isPhone()} value={q} onChange={(e) => { setQ(e.target.value); setActive(0) }} onKeyDown={onKey} placeholder={t('Search')} className="input h-10 pl-9" />
            </div>
          </div>
        )}
        <div ref={list} role="listbox" tabIndex={-1} onKeyDown={onKey} className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-1.5" autoFocus={!search}>
          {!shown.length && <p className="px-3 py-6 text-center text-sm text-muted">{t('No matches')}</p>}
          {shown.map((o, i) => {
            const sel = String(o.value) === String(value ?? '')
            return (
              <button key={String(o.value)} type="button" role="option" aria-selected={sel} data-i={i} onClick={() => pick(o)} onMouseEnter={() => setActive(i)}
                className={cls('flex w-full items-center gap-3 rounded-xl px-3 text-left transition', isPhone() ? 'min-h-[50px] text-[15px]' : 'min-h-[40px] text-[14px]',
                  sel ? 'bg-accent/10 font-semibold text-accent' : i === active ? 'bg-raised' : 'hover:bg-raised')}>
                <span className="min-w-0 flex-1"><span className="block truncate">{o.label}</span>{o.hint && <span className="block truncate text-[12px] font-normal text-muted">{o.hint}</span>}</span>
                {sel && <Check className="h-4 w-4 shrink-0" />}
              </button>
            )
          })}
        </div>
      </Panel>
    </>
  )
}

// ---------------------------------------------------------------- date & time
const pad = (n) => String(n).padStart(2, '0')
const parse = (v) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/.exec(v || '')
  return m ? { y: +m[1], mo: +m[2] - 1, d: +m[3], h: m[4] != null ? +m[4] : null, mi: m[5] != null ? +m[5] : null } : null
}
const MONTHS = (loc) => Array.from({ length: 12 }, (_, i) => new Date(Date.UTC(2020, i, 1)).toLocaleString(loc, { month: 'long', timeZone: 'UTC' }))
const WEEKDAYS = (loc) => Array.from({ length: 7 }, (_, i) => new Date(Date.UTC(2020, 5, 7 + i)).toLocaleString(loc, { weekday: 'narrow', timeZone: 'UTC' }))   // Sun..Sat
const QUICK = ['18:00', '19:00', '19:30', '20:00']

/** Today's date in Cambodia time, so "today" matches the site's dates. */
const todayKH = () => {
  const d = new Date(Date.now() + 7 * 3600 * 1000)
  return { y: d.getUTCFullYear(), mo: d.getUTCMonth(), d: d.getUTCDate() }
}

export function DateTimePicker({ value, onChange, mode = 'datetime', placeholder, className = '', min, title }) {
  const { t, lang } = useT()
  const loc = lang === 'km' ? 'km-KH' : lang === 'zh' ? 'zh-CN' : 'en-GB'
  const btn = useRef(null)
  const [open, setOpen] = useState(false)
  const cur = parse(value)
  const today = todayKH()
  const [view, setView] = useState({ y: cur?.y ?? today.y, mo: cur?.mo ?? today.mo })
  const [draft, setDraft] = useState(cur)
  useEffect(() => { if (open) { const c = parse(value); setDraft(c); setView({ y: c?.y ?? today.y, mo: c?.mo ?? today.mo }) } }, [open]) // eslint-disable-line react-hooks/exhaustive-deps
  const minP = parse(min)
  const withTime = mode === 'datetime'
  const fmt = (p) => {
    if (!p) return ''
    const d = new Date(Date.UTC(p.y, p.mo, p.d))
    const date = d.toLocaleDateString(loc, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
    return withTime && p.h != null ? `${date} · ${pad(p.h)}:${pad(p.mi ?? 0)}` : date
  }
  const out = (p) => (p ? `${p.y}-${pad(p.mo + 1)}-${pad(p.d)}${withTime ? `T${pad(p.h ?? 19)}:${pad(p.mi ?? 0)}` : ''}` : '')
  const first = new Date(Date.UTC(view.y, view.mo, 1)).getUTCDay()
  const daysIn = new Date(Date.UTC(view.y, view.mo + 1, 0)).getUTCDate()
  const cells = [...Array(first).fill(null), ...Array.from({ length: daysIn }, (_, i) => i + 1)]
  const key = (y, mo, d) => y * 10000 + mo * 100 + d
  const before = (d) => minP && key(view.y, view.mo, d) < key(minP.y, minP.mo, minP.d)
  const shift = (n) => setView((v) => { const m = v.mo + n; return { y: v.y + Math.floor(m / 12), mo: ((m % 12) + 12) % 12 } })
  const pickDay = (d, y = view.y, mo = view.mo) => {
    haptic('light')
    const next = { y, mo, d, h: draft?.h ?? (withTime ? 19 : null), mi: draft?.mi ?? 0 }
    setDraft(next)
    if (!withTime) { onChange(out(next)); setOpen(false) }
  }
  const setTime = (h, mi) => setDraft((p) => ({ ...(p || { ...today }), h: h ?? p?.h ?? 19, mi: mi ?? p?.mi ?? 0 }))
  const minutes = Array.from({ length: 12 }, (_, i) => i * 5)
  if (draft?.mi != null && draft.mi % 5) minutes.push(draft.mi)
  minutes.sort((a, b) => a - b)
  const months = MONTHS(loc)
  return (
    <>
      <button ref={btn} type="button" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open}
        className={cls('input flex items-center gap-2.5 text-left transition', open && 'border-accent ring-4 ring-accent/15', className)}>
        <Calendar className="h-4 w-4 shrink-0 text-muted" />
        <span className={cls('min-w-0 flex-1 truncate', !cur && 'text-muted')}>{cur ? fmt(cur) : (placeholder ?? (withTime ? t('Choose date & time') : t('Choose a date')))}</span>
        <ChevronDown className={cls('h-4 w-4 shrink-0 text-muted transition-transform', open && 'rotate-180')} />
      </button>
      <Panel anchor={btn} open={open} onClose={() => setOpen(false)} title={title || (withTime ? t('Date & time') : t('Date'))} width={withTime ? 520 : 320}>
        <div className={cls('min-h-0 overflow-y-auto overscroll-contain', withTime && 'sm:flex')}>
          {/* calendar */}
          <div className="p-3 sm:w-[300px] sm:shrink-0">
            <div className="flex items-center justify-between px-1 pb-2">
              <button type="button" onClick={() => shift(-1)} aria-label={t('Previous month')} className="grid h-9 w-9 place-items-center rounded-full transition hover:bg-raised active:scale-90"><ChevronLeft className="h-5 w-5" /></button>
              <p className="font-semibold">{months[view.mo]} {view.y}</p>
              <button type="button" onClick={() => shift(1)} aria-label={t('Next month')} className="grid h-9 w-9 place-items-center rounded-full transition hover:bg-raised active:scale-90"><ChevronRight className="h-5 w-5" /></button>
            </div>
            <div className="grid grid-cols-7 text-center text-[11px] font-semibold uppercase text-muted">{WEEKDAYS(loc).map((w, i) => <span key={i} className="py-1">{w}</span>)}</div>
            <div className="grid grid-cols-7 gap-y-1 text-center">
              {cells.map((d, i) => {
                if (!d) return <span key={`e${i}`} />
                const sel = draft && draft.y === view.y && draft.mo === view.mo && draft.d === d
                const isToday = today.y === view.y && today.mo === view.mo && today.d === d
                const off = before(d)
                return (
                  <button key={d} type="button" disabled={off} onClick={() => pickDay(d)}
                    className={cls('mx-auto grid h-10 w-10 place-items-center rounded-full text-[14px] tabular-nums transition active:scale-90 disabled:opacity-25',
                      sel ? 'bg-accent font-bold text-white shadow-[0_6px_16px_-6px_rgb(var(--accent))]' : isToday ? 'font-bold text-accent ring-1 ring-accent/50' : 'hover:bg-raised')}>{d}</button>
                )
              })}
            </div>
            <div className="mt-2 flex justify-between px-1">
              <button type="button" className="text-[13px] font-semibold text-muted hover:text-ink" onClick={() => { onChange(''); setOpen(false) }}>{t('Clear')}</button>
              <button type="button" className="text-[13px] font-semibold text-accent" onClick={() => { setView({ y: today.y, mo: today.mo }); pickDay(today.d, today.y, today.mo) }}>{t('Today')}</button>
            </div>
          </div>
          {/* time */}
          {withTime && (
            <div className="border-t border-line p-3 sm:w-[220px] sm:border-l sm:border-t-0">
              <p className="label">{t('Start time')}</p>
              <div className="mb-2.5 flex flex-wrap gap-1.5">
                {QUICK.map((q) => {
                  const [h, mi] = q.split(':').map(Number)
                  const on = draft?.h === h && draft?.mi === mi
                  return <button key={q} type="button" onClick={() => setTime(h, mi)} className={cls('rounded-full border px-3 py-1.5 text-[13px] font-semibold tabular-nums transition active:scale-95', on ? 'border-accent bg-accent text-white' : 'border-line hover:border-accent/60')}>{q}</button>
                })}
              </div>
              <div className="grid grid-cols-2 gap-2">
                <TimeColumn label={t('Hour')} items={Array.from({ length: 24 }, (_, i) => i)} value={draft?.h} fallback={19} onPick={(h) => setTime(h, null)} />
                <TimeColumn label={t('Minute')} items={minutes} value={draft?.mi} fallback={0} onPick={(mi) => setTime(null, mi)} />
              </div>
            </div>
          )}
        </div>
        {withTime && (
          <div className="flex shrink-0 items-center gap-3 border-t border-line p-3">
            <p className="min-w-0 flex-1 truncate text-[13px] text-muted">{draft ? fmt({ ...draft, h: draft.h ?? 19, mi: draft.mi ?? 0 }) : t('Pick a day')}</p>
            <button type="button" disabled={!draft} onClick={() => { haptic('success'); onChange(out(draft)); setOpen(false) }} className="btn-primary h-10 px-5">{t('Done')}</button>
          </div>
        )}
      </Panel>
    </>
  )
}

function TimeColumn({ label, items, value, onPick, fallback = null }) {
  const ref = useRef(null)
  // keep the chosen (or a sensible default) value in view, scrolling only this list, never the page
  useEffect(() => {
    const box = ref.current
    const el = box?.querySelector(`[data-n="${value ?? fallback}"]`)
    if (box && el) box.scrollTo({ top: el.offsetTop - box.clientHeight / 2 + el.clientHeight / 2, behavior: value == null ? 'auto' : 'smooth' })
  }, [value, fallback])
  return (
    <div>
      <p className="mb-1 text-center text-[11px] font-semibold uppercase text-muted">{label}</p>
      <div ref={ref} role="listbox" className="no-scrollbar relative h-[176px] overflow-y-auto overscroll-contain rounded-xl bg-raised p-1">
        {items.map((n) => (
          <button key={n} type="button" role="option" data-n={n} aria-selected={value === n} onClick={() => { haptic('light'); onPick(n) }}
            className={cls('block h-9 w-full rounded-lg text-[15px] tabular-nums transition', value === n ? 'bg-accent font-bold text-white' : 'hover:bg-surface')}>{pad(n)}</button>
        ))}
      </div>
    </div>
  )
}
