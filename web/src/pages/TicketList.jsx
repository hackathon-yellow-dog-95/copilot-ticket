import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, errorMessage } from '../api.js'
import { formatTime, PRIORITY_LABELS, STATUS_LABELS, ticketNumber } from '../tickets.js'

const PAGE_SIZE = 25

export default function TicketList() {
  const [searchParams, setSearchParams] = useSearchParams()
  const page = Math.max(1, Number(searchParams.get('page')) || 1)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    setError(null)
    api(`/tickets?page=${page}&page_size=${PAGE_SIZE}`)
      .then(setResult)
      .catch((err) => setError(errorMessage(err)))
  }, [page])

  const pages = result ? Math.max(1, Math.ceil(result.total / PAGE_SIZE)) : 1
  const goTo = (p) => setSearchParams({ page: String(p) })

  return (
    <section>
      <h2>Tickets</h2>
      <p>
        <Link to="/tickets/new">Raise a Ticket</Link>
      </p>
      {error && <p role="alert">{error}</p>}
      {!result && !error && <p>Loading…</p>}
      {result && result.total === 0 && <p>No Tickets yet.</p>}
      {result && result.total > 0 && (
        <>
          <table>
            <thead>
              <tr>
                <th>Ticket</th>
                <th>Title</th>
                <th>Status</th>
                <th>Priority</th>
                <th>Requester</th>
                <th>Assignee</th>
                <th>Last updated</th>
              </tr>
            </thead>
            <tbody>
              {result.items.map((t) => (
                <tr key={t.number}>
                  <td><Link to={`/tickets/${t.number}`}>{ticketNumber(t.number)}</Link></td>
                  <td><Link to={`/tickets/${t.number}`}>{t.title}</Link></td>
                  <td>{STATUS_LABELS[t.status]}</td>
                  <td>{PRIORITY_LABELS[t.priority]}</td>
                  <td>{t.requester.display_name}</td>
                  <td>{t.assignee ? t.assignee.display_name : 'Unassigned'}</td>
                  <td>{formatTime(t.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <nav aria-label="Pagination">
            <button type="button" onClick={() => goTo(page - 1)} disabled={page <= 1}>Previous</button>{' '}
            Page {page} of {pages} ({result.total} Tickets){' '}
            <button type="button" onClick={() => goTo(page + 1)} disabled={page >= pages}>Next</button>
          </nav>
        </>
      )}
    </section>
  )
}
