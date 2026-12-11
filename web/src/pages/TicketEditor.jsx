import { useState } from 'react'
import { api, errorMessage } from '../api.js'
import { useAuth } from '../auth.jsx'
import { canChangePriority, canEditText, PRIORITY_LABELS } from '../tickets.js'

// Edit title/description and Priority, offering only the fields the User may change.
export default function TicketEditor({ ticket, onChanged }) {
  const { user } = useAuth()
  const [form, setForm] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const editText = canEditText(ticket, user)
  const editPriority = canChangePriority(ticket, user)
  if (!editText && !editPriority) return null

  const start = () => {
    setError(null)
    setForm({ title: ticket.title, description: ticket.description, priority: ticket.priority })
  }
  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  async function save(e) {
    e.preventDefault()
    const body = {}
    if (editText && form.title !== ticket.title) body.title = form.title
    if (editText && form.description !== ticket.description) body.description = form.description
    if (editPriority && form.priority !== ticket.priority) body.priority = form.priority
    if (Object.keys(body).length === 0) return setForm(null)
    setBusy(true)
    setError(null)
    try {
      await api(`/tickets/${ticket.number}`, { method: 'PATCH', body })
      setForm(null)
      await onChanged()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (!form) {
    return (
      <p>
        <button type="button" onClick={start}>{editText ? 'Edit Ticket' : 'Change Priority'}</button>
      </p>
    )
  }

  return (
    <form onSubmit={save} aria-label="Edit Ticket">
      {editText && (
        <>
          <label>
            Title
            <input value={form.title} onChange={set('title')} maxLength={200} required />
          </label>
          <label>
            Description
            <textarea value={form.description} onChange={set('description')} rows={6} required />
          </label>
        </>
      )}
      {editPriority && (
        <label>
          Priority
          <select value={form.priority} onChange={set('priority')}>
            {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
      )}
      {error && <p role="alert">{error}</p>}
      <button type="submit" disabled={busy}>Save</button>{' '}
      <button type="button" disabled={busy} onClick={() => setForm(null)}>Cancel</button>
    </form>
  )
}
