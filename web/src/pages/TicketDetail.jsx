import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError, errorMessage } from '../api.js'
import { formatTime, PRIORITY_LABELS, STATUS_LABELS, ticketNumber } from '../tickets.js'

export default function TicketDetail() {
  const { number } = useParams()
  const [ticket, setTicket] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    setTicket(null)
    setError(null)
    api(`/tickets/${number}`)
      .then(setTicket)
      .catch((err) => setError(err instanceof ApiError && err.status === 404 ? 'Ticket not found.' : errorMessage(err)))
  }, [number])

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
    </article>
  )
}
