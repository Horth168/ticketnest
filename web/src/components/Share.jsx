// Share and Follow buttons used on concert and artist pages.
import { Check, Copy, Heart, Share2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useApp, useLink } from '../context/App'
import { useT } from '../i18n'
import { api } from '../lib/api'
import { cls } from '../lib/format'
import { TelegramIcon } from './Layout'
import { Modal } from './ui'

const FacebookIcon = (p) => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" {...p}><path d="M13.5 21v-7.5h2.6l.4-3h-3V8.6c0-.9.3-1.5 1.6-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4V10.5H7.9v3h2.6V21h3z" /></svg>
)

export function ShareButton({ url, title, className = 'btn-ghost h-11' }) {
  const { t } = useT()
  const { toast } = useApp()
  const [open, setOpen] = useState(false)
  const [copied, setCopied] = useState(false)
  const text = `${title} · TicketNest`
  const enc = encodeURIComponent
  const copy = async () => {
    try { await navigator.clipboard.writeText(url); setCopied(true); toast(t('Link copied')); setTimeout(() => setCopied(false), 1800) }
    catch { toast(t('Could not share'), 'error') }
  }
  const more = async () => {
    try { await navigator.share({ title, text, url }); setOpen(false) } catch (e) { if (e?.name !== 'AbortError') toast(t('Could not share'), 'error') }
  }
  const opt = 'flex flex-col items-center gap-2 rounded-2xl p-3 text-[13px] font-semibold transition hover:bg-raised active:scale-95'
  const icon = 'grid h-14 w-14 place-items-center rounded-full text-white shadow-card'
  return (
    <>
      <button onClick={() => setOpen(true)} className={className}><Share2 className="h-4 w-4" />{t('Share')}</button>
      <Modal open={open} onClose={() => setOpen(false)} title={t('Share with friends')}>
        <div className="grid grid-cols-4 gap-1">
          <a className={opt} href={`https://t.me/share/url?url=${enc(url)}&text=${enc(text)}`} target="_blank" rel="noreferrer" onClick={() => setOpen(false)}>
            <span className={cls(icon, 'bg-[#229ED9]')}><TelegramIcon className="h-6 w-6" /></span>Telegram</a>
          <a className={opt} href={`https://www.facebook.com/sharer/sharer.php?u=${enc(url)}`} target="_blank" rel="noreferrer" onClick={() => setOpen(false)}>
            <span className={cls(icon, 'bg-[#1877F2]')}><FacebookIcon className="h-7 w-7" /></span>Facebook</a>
          <button className={opt} onClick={copy}>
            <span className={cls(icon, copied ? 'bg-good' : 'bg-ink !text-bg')}>{copied ? <Check className="h-6 w-6" /> : <Copy className="h-6 w-6" />}</span>{copied ? t('Copied') : t('Copy link')}</button>
          {typeof navigator !== 'undefined' && navigator.share
            ? <button className={opt} onClick={more}><span className={cls(icon, 'holo-bg')}><Share2 className="h-6 w-6" /></span>{t('More')}</button>
            : <span />}
        </div>
        <p className="mt-3 truncate rounded-xl bg-raised px-3 py-2.5 text-[13px] text-muted">{url}</p>
      </Modal>
    </>
  )
}

// Follow an artist: the fan hears (Telegram + email) about new concerts and new tickets for them.
export function FollowButton({ artist, compact = false, className = '' }) {
  const { user, toast } = useApp()
  const { t } = useT()
  const nav = useNavigate()
  const link = useLink()
  const [s, setS] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { api(`/api/artists/${artist.slug}/follow`).then(setS).catch(() => {}) }, [artist.slug, user])
  const on = !!s?.following
  const toggle = async (e) => {
    e.preventDefault()
    if (!user) return nav(link(`/login?next=${encodeURIComponent(window.location.pathname)}`))
    setBusy(true)
    try {
      const r = await api(`/api/artists/${artist.slug}/follow`, { method: on ? 'DELETE' : 'POST' })
      setS((x) => ({ following: r.following, followers: Math.max(0, (x?.followers || 0) + (r.following ? 1 : -1)) }))
      toast(r.following
        ? (r.telegram ? t("You follow {name}. We'll message you about new concerts and tickets.", { name: artist.name })
          : t("You follow {name}. We'll email you about new concerts and tickets. Connect Telegram in your profile to get messages there too.", { name: artist.name }))
        : t('You unfollowed {name}', { name: artist.name }))
    } catch (err) { toast(err.message, 'error') } finally { setBusy(false) }
  }
  if (compact) {
    return (
      <button onClick={toggle} disabled={busy} aria-pressed={on}
        className={cls('inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[12px] font-semibold transition active:scale-95',
          on ? 'border-accent/40 bg-accent/10 text-accent' : 'border-line text-muted hover:border-accent/40 hover:text-accent', className)}>
        <Heart className={cls('h-3.5 w-3.5', on && 'fill-current')} />{on ? t('Following') : t('Follow')}
      </button>
    )
  }
  return (
    <button onClick={toggle} disabled={busy} aria-pressed={on}
      className={cls('btn h-11', on ? 'border border-accent/40 bg-accent/10 text-accent' : 'btn-holo', className)}>
      <Heart className={cls('h-4 w-4', on && 'fill-current')} />
      {on ? t('Following') : t('Follow {name}', { name: artist.name })}
      {s?.followers > 0 && <span className="rounded-full bg-black/10 px-1.5 text-[12px] tabular-nums">{s.followers}</span>}
    </button>
  )
}
