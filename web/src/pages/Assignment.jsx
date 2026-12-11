import { useEffect, useState } from 'react'
import { api, errorMessage } from '../api.js'
import { fetchAgents } from '../agents.js'
import { useAuth } from '../auth.jsx'

// Agent-only controls to assign a non-Closed Ticket to an active Agent, or unassign it.
export default function AssignmentControls({ ticket, onChanged }) {
  const { user } = useAuth()
  const isAgent = user?.role === 'agent'
  const [agents, setAgents] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!isAgent) return
    fetchAgents({ includeDeactivated: false })
      .then(setAgents)
      .catch((err) => setError(errorMessage(err)))
  }, [isAgent])

  if (!isAgent || ticket.status === 'closed') return null

  async function assign(assigneeId) {
    setBusy(true)
    setError(null)
    try {
      await api(`/tickets/${ticket.number}/assignee`, { method: 'POST', body: { assignee_id: assigneeId } })
      await onChanged()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const assigneeId = ticket.assignee?.id
  return (
    <section aria-label="Assignment">
      <label>
        Assignee{' '}
        <select
          value={assigneeId ?? ''}
          disabled={busy}
          onChange={(e) => assign(e.target.value === '' ? null : Number(e.target.value))}
        >
          <option value="">Unassigned</option>
          {agents.map((a) => (
            <option key={a.id} value={a.id}>{a.display_name}</option>
          ))}
        </select>
      </label>{' '}
      {assigneeId !== user.id && (
        <button type="button" disabled={busy} onClick={() => assign(user.id)}>Assign to me</button>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
