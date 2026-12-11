import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, errorMessage } from '../api.js'
import { fetchAgents } from '../agents.js'
import { useAuth } from '../auth.jsx'
import { formatTime, PRIORITY_LABELS, STATUS_LABELS, ticketNumber } from '../tickets.js'

const PAGE_SIZE = 25
const FILTERS = ['status', 'priority', 'assignee', 'q']

export default function TicketList() {
  const { user } = useAuth()
  const isAgent = user?.role === 'agent'
  const [searchParams, setSearchParams] = useSearchParams()
  const page = Math.max(1, Number(searchParams.get('page')) || 1)
  const filters = Object.fromEntries(FILTERS.map((f) => [f, searchParams.get(f) || '']))
  const filterQuery = FILTERS.filter((f) => filters[f])
    .map((f) => `&${f}=${encodeURIComponent(filters[f])}`)
    .join('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState(filters.q)
  const [agents, setAgents] = useState([])

  useEffect(() => {
    setError(null)
    api(`/tickets?page=${page}&page_size=${PAGE_SIZE}${filterQuery}`)
      .then(setResult)
      .catch((err) => setError(errorMessage(err)))
  }, [page, filterQuery])

  useEffect(() => {
    if (!isAgent) return
    // The filter offers every Agent, so Tickets still assigned to Deactivated ones can be found.
    fetchAgents({ includeDeactivated: true })
      .then(setAgents)
      .catch(() => setAgents([]))
  }, [isAgent])

  const pages = result ? Math.max(1, Math.ceil(result.total / PAGE_SIZE)) : 1
  const update = (changes) => {
    const next = { ...filters, page: '1', ...changes }
    setSearchParams(Object.fromEntries(Object.entries(next).filter(([, v]) => v)))
  }
  const goTo = (p) => update({ page: String(p) })
  const filtered = FILTERS.some((f) => filters[f])

  return (
    <section>
      <h2>Tickets</h2>
      <p>
        <Link to="/tickets/new">Raise a Ticket</Link>
      </p>
      <form
        aria-label="Filter Tickets"
        onSubmit={(e) => {
          e.preventDefault()
          update({ q: search.trim() })
        }}
      >
        <label>
          Status{' '}
          <select value={filters.status} onChange={(e) => update({ status: e.target.value })}>
            <option value="">Any</option>
            {Object.entries(STATUS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>{' '}
        <label>
          Priority{' '}
          <select value={filters.priority} onChange={(e) => update({ priority: e.target.value })}>
            <option value="">Any</option>
            {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>{' '}
        {isAgent && (
          <>
            <label>
              Assignee{' '}
              <select value={filters.assignee} onChange={(e) => update({ assignee: e.target.value })}>
                <option value="">Anyone</option>
                <option value="me">Me</option>
                <option value="none">Unassigned</option>
                {agents
                  .filter((a) => a.id !== user.id)
                  .map((a) => (
                    <option key={a.id} value={String(a.id)}>{a.display_name}</option>
                  ))}
              </select>
            </label>{' '}
          </>
        )}
        <label>
          Title{' '}
          <input type="search" value={search} maxLength={200} onChange={(e) => setSearch(e.target.value)} />
        </label>{' '}
        <button type="submit">Search</button>{' '}
        {filtered && (
          <button
            type="button"
            onClick={() => {
              setSearch('')
              update({ status: '', priority: '', assignee: '', q: '' })
            }}
          >
            Clear filters
          </button>
        )}
      </form>
      {error && <p role="alert">{error}</p>}
      {!result && !error && <p>Loading…</p>}
      {result && result.total === 0 && <p>{filtered ? 'No Tickets match these filters.' : 'No Tickets yet.'}</p>}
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
