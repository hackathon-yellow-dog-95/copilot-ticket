import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, errorMessage } from '../api.js'
import { PRIORITY_LABELS } from '../tickets.js'

export default function NewTicket() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ title: '', description: '', priority: 'medium' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const ticket = await api('/tickets', { method: 'POST', body: form })
      navigate(`/tickets/${ticket.number}`)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} aria-label="Raise a Ticket">
      <h2>Raise a Ticket</h2>
      <label>
        Title
        <input value={form.title} onChange={set('title')} maxLength={200} required />
      </label>
      <label>
        Description
        <textarea value={form.description} onChange={set('description')} rows={6} required />
      </label>
      <label>
        Priority
        <select value={form.priority} onChange={set('priority')}>
          {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </label>
      {error && <p role="alert">{error}</p>}
      <button type="submit" disabled={busy}>Raise Ticket</button>{' '}
      <Link to="/">Cancel</Link>
    </form>
  )
}
