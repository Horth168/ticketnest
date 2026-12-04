// "Turn on Telegram alerts": opens the TicketNest bot, where pressing Start switches alerts on.
// Hidden once the bot can message this person.
import { BellRing, Check } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useT } from '../i18n'
import { api } from '../lib/api'
import { openExternal } from '../lib/telegram'

export default function TelegramAlerts({ title = 'Know the moment your ticket sells' }) {
  const { t } = useT()
  const [d, setD] = useState(null)
  const wasOff = useRef(false)
  useEffect(() => {
    // check again when they come back from Telegram (this also renews the link)
    const load = () => document.visibilityState === 'visible' && api('/api/account/telegram-alerts').then((r) => { if (!r.on) wasOff.current = true; setD(r) }).catch(() => {})
    load()
    document.addEventListener('visibilitychange', load)
    window.addEventListener('focus', load)
    return () => { document.removeEventListener('visibilitychange', load); window.removeEventListener('focus', load) }
  }, [])
  if (!d || (d.on && !wasOff.current) || (!d.on && !d.url)) return null
  if (d.on) return (
    <p role="status" className="card rise flex items-center gap-2 border-good/40 p-4 text-sm font-semibold text-good"><Check className="h-5 w-5 shrink-0" />{t('Telegram alerts are on')}</p>
  )
  return (
    <section className="card rise flex flex-col gap-4 border-accent/40 p-5 sm:flex-row sm:items-center">
      <div className="flex flex-1 items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-accent/10 text-accent"><BellRing className="h-5 w-5" /></span>
        <div><p className="font-semibold">{t(title)}</p>
          <p className="mt-0.5 text-[13px] text-muted">{t('Tap the button, then press Start in Telegram.')}</p></div>
      </div>
      <button type="button" className="btn-accent shrink-0" onClick={() => openExternal(d.url)}>{t('Turn on Telegram alerts')}</button>
    </section>
  )
}
