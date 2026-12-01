// Admin: concerts customers asked us to add. Approve (optionally correcting the details, or linking to a concert
// that is already on TicketNest) or reject. The same Approve / Reject buttons also arrive in the Telegram group.
import { AlertTriangle, Check, ExternalLink, X } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, Empty, Field, Loading, Modal } from '../../components/ui'
import { useApp } from '../../context/App'
import { api } from '../../lib/api'
import { dateTime } from '../../lib/format'
import { H, Tabs } from './AdminApp'

const TONE = { pending: 'warn', approved: 'good', rejected: 'bad' }
const localInput = (iso) => {
  const d = new Date(iso)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export default function ConcertRequests() {
  const { toast } = useApp()
  const [status, setStatus] = useState('pending')
  const [data, setData] = useState(null)
  const [approve, setApprove] = useState(null)
  const [reject, setReject] = useState(null)
  const load = useCallback(() => api(`/api/admin/concert-requests?status=${status}`).then(setData).catch((e) => toast(e.message, 'error')), [status, toast])
  useEffect(() => { setData(null); load() }, [load])
  return (
    <div className="max-w-4xl">
      <H title="Concert requests" sub="Concerts customers want to sell tickets for. Check it is a real, announced concert, then approve to publish it. Customers are told to expect an answer within 2–3 hours." />
      <Tabs value={status} onChange={setStatus} options={[['pending', `Waiting${data && status === 'pending' ? ` ${data.pending}` : ''}`], ['approved', 'Approved'], ['rejected', 'Rejected'], ['', 'All']]} />
      {!data ? <Loading /> : !data.items.length ? <Empty title={status === 'pending' ? 'No requests waiting' : 'Nothing here'}>New requests also arrive in the Telegram admin group.</Empty> : (
        <div className="space-y-3">
          {data.items.map((r) => (
            <div key={r.id} className="card p-4 sm:p-5">
              <div className="flex flex-wrap items-start gap-3">
                <div className="min-w-0 flex-1">
                  <p className="eyebrow">{r.artist_name}</p>
                  <p className="font-semibold">{r.title}</p>
                  <p className="text-[13px] text-muted">{dateTime(r.starts_at)} · {r.venue}, {r.city}, {r.country}</p>
                </div>
                <Badge tone={TONE[r.status]}>{r.status}</Badge>
              </div>
              <div className="mt-3 grid gap-x-6 gap-y-1 text-[13px] sm:grid-cols-2">
                <p><span className="text-muted">Request:</span> #{r.id} · {dateTime(r.created_at)}</p>
                <p className="min-w-0 truncate"><span className="text-muted">From:</span> {r.user ? <>{r.user.name}{r.user.telegram_username ? <> · <a className="text-accent" href={`https://t.me/${r.user.telegram_username}`} target="_blank" rel="noreferrer">@{r.user.telegram_username}</a></> : r.user.email ? ` · ${r.user.email}` : ''}</> : '—'}</p>
                <p><span className="text-muted">Ticket types:</span> {r.categories || '— (will use "General")'}</p>
                {r.link && <p className="min-w-0 truncate"><span className="text-muted">Link:</span> <a className="inline-flex items-center gap-1 text-accent" href={r.link} target="_blank" rel="noreferrer noopener">{r.link.replace(/^https?:\/\//, '').slice(0, 48)}<ExternalLink className="h-3 w-3" /></a></p>}
              </div>
              {r.notes && <p className="mt-2 whitespace-pre-line rounded-xl bg-raised p-3 text-[13px]">{r.notes}</p>}
              {r.possible_duplicate && (
                <p className="mt-3 flex items-start gap-2 rounded-xl bg-warn/10 p-3 text-[13px] text-warn"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>Looks like <b>{r.possible_duplicate.title}</b> ({dateTime(r.possible_duplicate.starts_at)}) is already on TicketNest. Approving links the customer to it instead of creating a copy.</span></p>
              )}
              {r.status === 'approved' && r.concert && <p className="mt-3 text-[13px]"><span className="text-muted">Published as:</span> <Link className="text-accent" to="/admin/concerts">{r.concert.title}</Link> · add a poster and seat map in Concerts.</p>}
              {r.status === 'rejected' && r.admin_note && <p className="mt-3 text-[13px] text-bad">Reason: {r.admin_note}</p>}
              {r.status === 'pending' && (
                <div className="mt-4 flex flex-wrap gap-2">
                  <button className="btn-accent flex-1 sm:flex-none" onClick={() => setApprove(r)}><Check className="h-4 w-4" />{r.possible_duplicate ? 'Approve (link existing)' : 'Review & approve'}</button>
                  <button className="btn-danger flex-1 sm:flex-none" onClick={() => setReject(r)}><X className="h-4 w-4" />Reject</button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
      <ApproveModal r={approve} onClose={() => setApprove(null)} onDone={() => { setApprove(null); toast('Concert published. The customer was told.'); load() }} />
      <RejectModal r={reject} onClose={() => setReject(null)} onDone={() => { setReject(null); toast('Request rejected. The customer was told.'); load() }} />
    </div>
  )
}

function ApproveModal({ r, onClose, onDone }) {
  const { toast } = useApp()
  const [f, setF] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    if (r) setF({ artist_name: r.artist_name, title: r.title, venue: r.venue, city: r.city, country: r.country,
                  starts_at: localInput(r.starts_at), categories: r.categories })
  }, [r])
  if (!r || !f) return null
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }))
  const send = async (body) => {
    setBusy(true)
    try { await api(`/api/admin/concert-requests/${r.id}/approve`, { method: 'POST', body }); onDone() } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
  }
  return (
    <Modal open onClose={onClose} title="Approve concert request">
      {r.possible_duplicate ? (
        <div className="space-y-3">
          <p className="text-sm">This concert seems to be on TicketNest already: <b>{r.possible_duplicate.title}</b> ({dateTime(r.possible_duplicate.starts_at)}).</p>
          <button className="btn-accent w-full" disabled={busy} onClick={() => send({ concert_id: r.possible_duplicate.id })}>Link to the existing concert</button>
          <p className="text-center text-[12px] text-muted">or create a separate concert with the details below</p>
        </div>
      ) : <p className="mb-3 text-[13px] text-muted">Correct anything that's wrong, then publish. You can add the poster, seat map and face values later in Concerts.</p>}
      <div className="mt-3 space-y-3">
        <Field label="Artist (an existing artist with the same name is reused)"><input className="input" value={f.artist_name} onChange={set('artist_name')} /></Field>
        <Field label="Concert name"><input className="input" value={f.title} onChange={set('title')} /></Field>
        <Field label="Date and start time"><input className="input" type="datetime-local" value={f.starts_at} onChange={set('starts_at')} /></Field>
        <Field label="Venue"><input className="input" value={f.venue} onChange={set('venue')} /></Field>
        <div className="grid grid-cols-2 gap-2">
          <Field label="City"><input className="input" value={f.city} onChange={set('city')} /></Field>
          <Field label="Country"><input className="input" value={f.country} onChange={set('country')} /></Field>
        </div>
        <Field label="Ticket categories" hint='Comma separated. Empty = one "General" category.'><input className="input" value={f.categories} onChange={set('categories')} /></Field>
        <button className="btn-primary w-full" disabled={busy || !f.title.trim() || !f.artist_name.trim() || !f.starts_at}
          onClick={() => send({ ...f, starts_at: new Date(f.starts_at).toISOString() })}>{busy ? 'Publishing…' : 'Approve & publish concert'}</button>
      </div>
    </Modal>
  )
}

function RejectModal({ r, onClose, onDone }) {
  const { toast } = useApp()
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (r) setReason('') }, [r])
  if (!r) return null
  return (
    <Modal open onClose={onClose} title="Reject concert request">
      <Field label="Reason (shown to the customer)"><textarea className="input min-h-[90px]" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. We couldn't find an official announcement for this concert" maxLength={500} /></Field>
      <button className="btn-danger mt-4 w-full" disabled={busy} onClick={async () => {
        setBusy(true)
        try { await api(`/api/admin/concert-requests/${r.id}/reject`, { method: 'POST', body: { reason } }); onDone() } catch (e) { toast(e.message, 'error') } finally { setBusy(false) }
      }}>Reject request</button>
    </Modal>
  )
}
