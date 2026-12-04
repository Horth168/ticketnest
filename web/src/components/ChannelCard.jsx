// Invite to the public Telegram channel, where every new concert, ticket and price drop is posted.
import { useApp } from '../context/App'
import { useT } from '../i18n'
import { openExternal } from '../lib/telegram'
import { TelegramIcon } from './Layout'
import { Reveal } from './Motion'

export default function ChannelCard({ className = 'mt-10' }) {
  const { settings } = useApp()
  const { t } = useT()
  const url = settings?.telegram?.channel_url
  if (!url) return null
  return (
    <Reveal as="section" className={`card flex flex-col gap-4 border-[#229ED9]/30 p-5 sm:flex-row sm:items-center sm:p-6 ${className}`}>
      <div className="flex flex-1 items-center gap-4">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-[#229ED9] text-white"><TelegramIcon className="h-6 w-6" /></span>
        <div>
          <p className="font-display text-lg font-bold leading-snug">{t('See new tickets first')}</p>
          <p className="mt-0.5 text-[13.5px] leading-snug text-muted">{t('New concerts, tickets and price drops are posted in our Telegram channel.')}</p>
        </div>
      </div>
      <button type="button" onClick={() => openExternal(url)} className="btn shrink-0 bg-[#1B86BA] px-5 py-3 text-white hover:brightness-110">{t('Join the channel')}</button>
    </Reveal>
  )
}
