import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError, errorMessage } from '../api.js'
import { useAuth } from '../auth.jsx'
import { CommentBox, Timeline } from './Timeline.jsx'
import AssignmentControls from './Assignment.jsx'
import TicketEditor from './TicketEditor.jsx'
import { formatTime, PRIORITY_LABELS, STATUS_LABELS, statusActions, ticketNumber } from '../tickets.js'

function StatusActions({ ticket, onChanged }) {
  const { user } = useAuth()
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const actions = statusActions(ticket, user)
  if (actions.length === 0) return null

  async function change(status) {
    setBusy(true)
    setError(null)
    try {
      await api(`/tickets/${ticket.number}/status`, { method: 'POST', body: { status } })
      await onChanged()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-label="Status actions">
      {actions.map(({ status, label }) => (
        <button key={status} type="button" disabled={busy} onClick={() => change(status)} style={{ marginRight: '0.5em' }}>
          {label}
        </button>
      ))}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}

export default function TicketDetail() {
  const { number } = useParams()
  const [ticket, setTicket] = useState(null)
  const [timeline, setTimeline] = useState([])
  const [error, setError] = useState(null)

  const load = useCallback(
    () =>
      Promise.all([api(`/tickets/${number}`), api(`/tickets/${number}/timeline`)])
        .then(([t, entries]) => {
          setTicket(t)
          setTimeline(entries)
        })
        .catch((err) => setError(err instanceof ApiError && err.status === 404 ? 'Ticket not found.' : errorMessage(err))),
    [number],
  )

  useEffect(() => {
    setTicket(null)
    setTimeline([])
    setError(null)
    load()
  }, [load])

  if (error) {
    return (
      <section>
        <p role="alert">{error}</p>
        <Link to="/">Back to Tickets</Link>
      </section>
    )
  }
  if (!ticket) return <p>Loading…</p>

  return (
    <article>
      <p><Link to="/">Back to Tickets</Link></p>
      <h2>{ticketNumber(ticket.number)} {ticket.title}</h2>
      <dl>
        <dt>Status</dt>
        <dd>{STATUS_LABELS[ticket.status]}</dd>
        <dt>Priority</dt>
        <dd>{PRIORITY_LABELS[ticket.priority]}</dd>
        <dt>Requester</dt>
        <dd>{ticket.requester.display_name}</dd>
        <dt>Assignee</dt>
        <dd>{ticket.assignee ? ticket.assignee.display_name : 'Unassigned'}</dd>
        <dt>Raised</dt>
        <dd>{formatTime(ticket.created_at)}</dd>
        <dt>Last updated</dt>
        <dd>{formatTime(ticket.updated_at)}</dd>
      </dl>
      <StatusActions ticket={ticket} onChanged={load} />
      <AssignmentControls ticket={ticket} onChanged={load} />
      <h3>Description</h3>
      <p style={{ whiteSpace: 'pre-wrap' }}>{ticket.description}</p>
      <TicketEditor key={ticket.updated_at} ticket={ticket} onChanged={load} />
      <h3>Timeline</h3>
      <Timeline entries={timeline} />
      {ticket.status === 'closed'
        ? <p>This Ticket is Closed; no further Comments can be added.</p>
        : <CommentBox number={ticket.number} onPosted={load} />}
    </article>
  )
}
