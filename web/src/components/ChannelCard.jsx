// Invite to the public Telegram channel, where every new concert, ticket and price drop is posted.
// Holographic card: a light runs around the edge and sample channel alerts keep arriving (see .ch-* in index.css).
import { BellRing, Send, Sparkles, Ticket, TrendingDown } from 'lucide-react'
import { useApp } from '../context/App'
import { useT } from '../i18n'
import { haptic, openExternal } from '../lib/telegram'
import { Reveal } from './Motion'

// the kinds of posts the channel gets (no made-up tickets or prices)
const ALERTS = [[Ticket, 'New ticket on sale', 'bg-[#7C5CFF]'], [TrendingDown, 'Price drop', 'bg-[#E0489E]'], [Sparkles, 'New concert added', 'bg-[#1B86BA]']]

export default function ChannelCard({ className = 'mt-10' }) {
  const { settings } = useApp()
  const { t } = useT()
  const url = settings?.telegram?.channel_url
  if (!url) return null
  return (
    <Reveal as="section" className={`ch-card relative isolate overflow-hidden rounded-[28px] p-[1.5px] text-white ${className}`}>
      <span aria-hidden="true" className="ch-edge" />
      <div className="relative flex flex-col gap-5 overflow-hidden rounded-[26.5px] bg-[#0D0A26] p-5 sm:flex-row sm:items-center sm:gap-8 sm:p-8">
        <span aria-hidden="true" className="ch-aurora" />
        <div aria-hidden="true" className="ch-stack relative mx-auto h-[118px] w-full max-w-[300px] shrink-0 sm:order-2 sm:mx-0 sm:w-[290px]">
          {ALERTS.map(([Icon, label, tone], i) => (
            <div key={label} className="ch-alert absolute inset-x-0 bottom-0 rounded-2xl border border-white/15 bg-[#211A4D] p-3 shadow-[0_18px_40px_-16px_rgba(0,0,0,.8)]" style={{ animationDelay: `${i * -3}s` }}>
              <div className="ch-body flex items-center gap-3">
                <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl ${tone}`}><Icon className="h-5 w-5" /></span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[11.5px] font-medium text-white/65">TicketNest</span>
                  <span className="block truncate text-[14.5px] font-semibold">{t(label)}</span>
                </span>
                <BellRing className="ch-bell h-4 w-4 shrink-0 text-[#FF9AD5]" />
              </div>
            </div>
          ))}
        </div>
        <div className="relative flex-1">
          <p className="font-display text-[26px] font-bold leading-[1.1] sm:text-[32px]">{t('See new tickets first')}</p>
          <p className="mt-2 max-w-md text-[14px] leading-relaxed text-white/75">{t('New concerts, tickets and price drops are posted in our Telegram channel.')}</p>
          <button type="button" onClick={() => { haptic('light'); openExternal(url) }}
            className="ch-btn group relative mt-5 flex w-full items-center justify-center gap-2.5 overflow-hidden rounded-2xl px-7 py-4 text-[16px] font-bold text-[#150F3D] transition-transform duration-200 hover:-translate-y-0.5 active:scale-[.97] sm:w-auto">
            <span aria-hidden="true" className="ch-shine" />
            <span className="relative">{t('Join the channel')}</span>
            <Send className="ch-plane relative h-5 w-5" strokeWidth={2.4} />
          </button>
        </div>
      </div>
    </Reveal>
  )
}
