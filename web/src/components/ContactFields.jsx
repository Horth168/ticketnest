// How we reach a buyer or seller: a Telegram username, or a phone number when they have no username.
import { useT } from '../i18n'
import TelegramAlerts from './TelegramAlerts'
import { Field } from './ui'

export const canReach = (username, phone) => username.replace('@', '').trim().length >= 4 || phone.replace(/\D/g, '').length >= 8

export default function ContactFields({ username, phone, onUsername, onPhone, alertsTitle }) {
  const { t } = useT()
  return (
    <>
      <p className="text-sm text-muted">{t('Enter your Telegram username, or your phone number if you have no username.')}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('Telegram username')}><input className="input" value={username} onChange={(e) => onUsername(e.target.value)} placeholder="@username" autoCapitalize="none" /></Field>
        <Field label={t('Phone number')} hint={t('Use the number of your Telegram account')}><input className="input" value={phone} onChange={(e) => onPhone(e.target.value)} placeholder="012 345 678" inputMode="tel" autoComplete="tel" /></Field>
      </div>
      <TelegramAlerts title={alertsTitle} />
    </>
  )
}
