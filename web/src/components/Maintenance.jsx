// Full-screen "under maintenance" cover, shown by itself while our server is down (lib/status) and removed by
// itself when it is back. It covers the page instead of replacing it, so anything being typed is kept.
import { RefreshCw, Send, Wrench } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useT } from '../i18n'
import { checkNow, useDown } from '../lib/status'
import { Logo, Spinner } from './ui'

const CHANNEL = 'tn-channel'
// The channel link comes from the public settings, which can't be loaded during an outage: remember it.
export function rememberChannel(url) {
  try { if (url?.startsWith('https://t.me/')) localStorage.setItem(CHANNEL, url) } catch { /* private mode */ }
}
function savedChannel() {
  try { const u = localStorage.getItem(CHANNEL); return u?.startsWith('https://t.me/') ? u : '' } catch { return '' }
}

export function MaintenanceHost() {
  return useDown() ? <Maintenance /> : null
}

function Maintenance() {
  const { t } = useT()
  const [checking, setChecking] = useState(false)
  const channel = savedChannel()
  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    document.activeElement?.blur?.()
    return () => { document.body.style.overflow = prev }
  }, [])
  const retry = async () => {
    setChecking(true)
    await Promise.all([checkNow(), new Promise((r) => setTimeout(r, 700))])
    setChecking(false)
  }
  return (
    <div role="alertdialog" aria-modal="true" aria-labelledby="mt-title"
      className="fixed inset-0 z-[300] overflow-y-auto bg-bg text-ink">
      <div className="flex min-h-full flex-col items-center justify-center px-5 pb-[calc(24px+var(--safe-bottom))] pt-[calc(24px+var(--safe-top))]">
        <Logo />
        <div className="rise mt-8 w-full max-w-[400px] overflow-hidden rounded-[28px] border border-line bg-surface shadow-lift">
          <div className="relative grid h-36 place-items-center text-white"
            style={{ backgroundImage: 'linear-gradient(115deg, #5B3DF5 0%, #B24BE8 60%, #E0529F 100%)' }}>
            <span className="grid h-16 w-16 place-items-center rounded-2xl bg-white/20"><Wrench className="h-8 w-8" aria-hidden /></span>
          </div>
          {/* ticket perforation */}
          <div className="relative h-0 border-t-2 border-dashed border-line" aria-hidden>
            <span className="absolute -left-3 -top-3 h-6 w-6 rounded-full bg-bg" />
            <span className="absolute -right-3 -top-3 h-6 w-6 rounded-full bg-bg" />
          </div>
          <div className="px-6 pb-6 pt-7 text-center">
            <h1 id="mt-title" className="font-display text-[26px] font-bold leading-tight">{t("We'll be right back")}</h1>
            <p className="mt-2.5 text-[15px] leading-relaxed text-muted">
              {t('TicketNest is under maintenance. This page will open again by itself as soon as we are back.')}
            </p>
            <p className="mt-4 rounded-2xl bg-raised px-4 py-3 text-[13.5px] leading-relaxed">
              {t('Just paid for a ticket? Keep your receipt and please do not pay again.')}
            </p>
            <div className="mt-5 grid gap-2.5">
              <button className="btn-accent h-12 text-[15px]" onClick={retry} disabled={checking}>
                {checking ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" aria-hidden />} {t('Try again')}
              </button>
              {channel && (
                <a className="btn-ghost h-12 text-[15px]" href={channel} target="_blank" rel="noreferrer">
                  <Send className="h-4 w-4" aria-hidden /> {t('Our Telegram channel')}
                </a>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
