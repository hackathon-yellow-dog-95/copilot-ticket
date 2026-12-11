import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError, errorMessage } from '../api.js'
import { CommentBox, Timeline } from './Timeline.jsx'
import { formatTime, PRIORITY_LABELS, STATUS_LABELS, ticketNumber } from '../tickets.js'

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
      <h3>Description</h3>
      <p style={{ whiteSpace: 'pre-wrap' }}>{ticket.description}</p>
      <h3>Timeline</h3>
      <Timeline entries={timeline} />
      <CommentBox number={ticket.number} onPosted={load} />
    </article>
  )
}
