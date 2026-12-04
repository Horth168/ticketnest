export const cls = (...a) => a.filter(Boolean).join(' ')

// money is always integer cents from the API
export const usd = (cents, { decimals } = {}) => {
  if (cents == null) return '—'
  const d = decimals ?? (cents % 100 === 0 ? 0 : 2)
  return '$' + (cents / 100).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d })
}
export const usd2 = (cents) => usd(cents, { decimals: 2 })
export const khr = (cents, rate) => `៛${(Math.round((cents * rate) / 10000) * 100).toLocaleString('en-US')}`
export const pct = (bps) => `${(bps / 100).toLocaleString('en-US', { maximumFractionDigits: 2 })}%`

const TZ = 'Asia/Phnom_Penh'
// set by the language provider so every date follows the chosen language
let LOC = 'en-GB'
export const setFormatLocale = (l) => { LOC = l }
// every date is shown in Cambodia time (where TicketNest and its customers are), whatever the device's time zone
export const dateLong = (iso) => iso ? new Date(iso).toLocaleDateString(LOC, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: TZ }) : ''
export const dateShort = (iso) => iso ? new Date(iso).toLocaleDateString(LOC, { day: 'numeric', month: 'short', timeZone: TZ }) : ''
export const time = (iso) => iso ? new Date(iso).toLocaleTimeString(LOC, { hour: '2-digit', minute: '2-digit', timeZone: TZ }) : ''
export const dateTime = (iso) => iso ? new Date(iso).toLocaleString(LOC, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: TZ }) : ''
const LOC2 = () => (LOC === 'en-GB' ? 'en-US' : LOC)
export const dayParts = (iso) => {
  const d = new Date(iso)
  const part = (o) => d.toLocaleString(LOC2(), { ...o, timeZone: TZ })
  return { day: Number(new Intl.DateTimeFormat('en-US', { day: 'numeric', timeZone: TZ }).format(d)), mon: part({ month: 'short' }).toUpperCase(), dow: part({ weekday: 'short' }) }
}
/** Show days of a (possibly multi-day) concert: c.days from the API, or just its start. */
export const concertDays = (c) => (c?.days?.length ? c.days : c?.starts_at ? [c.starts_at] : [])
/** "16–17 JAN" style badge parts for a concert card. */
// Days from today (Cambodia time) to the next show day still to come: 0 today, 1 tomorrow; null when all have passed.
export const daysUntil = (c) => {
  const key = (ms) => new Date(ms).toLocaleDateString('en-CA', { timeZone: TZ })
  const now = Date.now()
  const next = concertDays(c).find((d) => new Date(d).getTime() + 3 * 3600e3 > now)   // still "on" for 3h after it starts
  if (!next) return null
  return Math.round((new Date(key(new Date(next).getTime())) - new Date(key(now))) / 864e5)
}
export const whenLabel = (n, t) => n == null || n > 30 ? null : n <= 0 ? t('Today') : n === 1 ? t('Tomorrow') : t('In {n} days', { n })

export const dayRange = (c) => {
  const days = concertDays(c)
  const a = dayParts(days[0]), b = dayParts(days[days.length - 1])
  if (days.length < 2) return { ...a, multi: false }
  return { day: a.mon === b.mon ? `${a.day}–${b.day}` : `${a.day}–${b.day}`, mon: a.mon === b.mon ? a.mon : `${a.mon}–${b.mon}`, dow: `${a.dow}–${b.dow}`, multi: true, count: days.length }
}
/** "Sat 16 Jan" / "Day 2 · Sun 17 Jan" label for a listing's show day. */
export const showDayLabel = (c, iso, t = (x, v) => x.replace('{n}', v?.n)) => {
  const days = concertDays(c)
  if (!iso || days.length < 2) return ''
  const i = days.findIndex((d) => Math.abs(new Date(d) - new Date(iso)) < 60000)
  const p = dayParts(iso)
  return `${i >= 0 ? `${t('Day {n}', { n: i + 1 })} · ` : ''}${p.dow} ${p.day} ${p.mon.charAt(0)}${p.mon.slice(1).toLowerCase()}`
}

export const ORDER_STATUS = {
  awaiting_payment: ['Awaiting payment', 'warn'], paid: ['Paid', 'good'], preparing: ['Preparing ticket', 'accent'],
  awaiting_delivery: ['Awaiting delivery', 'accent'], delivered: ['Delivered', 'good'], completed: ['Completed', 'good'],
  cancelled: ['Cancelled', 'muted'], refunded: ['Refunded', 'muted'],
}
export const LISTING_STATUS = {
  pending: ['Pending approval', 'warn'], approved: ['Approved', 'good'], rejected: ['Rejected', 'bad'],
  available: ['Available', 'good'], reserved: ['Reserved', 'accent'], sold: ['Sold', 'muted'],
  cancelled: ['Cancelled', 'muted'], disabled: ['Disabled', 'bad'], paused: ['Hidden', 'warn'],
}
export const TICKET_TYPES = { e_ticket: 'E-ticket (PDF / QR)', mobile_transfer: 'Mobile transfer', paper: 'Paper ticket', other: 'Other' }

export const newKey = () => (crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`).replace(/[^a-zA-Z0-9-]/g, '').slice(0, 40)

/** Date boxes (<input type="datetime-local">) always mean Cambodia time (UTC+7, no daylight saving), the same
 *  time zone the site shows dates in, whatever time zone the admin's or customer's device is set to.
 *  (Slicing the ISO string used to show UTC as if it were local time, which moved the date on every save.) */
const KH_OFFSET_MS = 7 * 60 * 60 * 1000
export function toLocalInput(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return new Date(d.getTime() + KH_OFFSET_MS).toISOString().slice(0, 16)
}
/** Value of a datetime-local box (Cambodia time) -> ISO string in UTC for the API. */
export function fromLocalInput(value) {
  if (!value) return null
  const d = new Date(`${value.length === 16 ? `${value}:00` : value}+07:00`)
  return Number.isNaN(d.getTime()) ? null : d.toISOString()
}
