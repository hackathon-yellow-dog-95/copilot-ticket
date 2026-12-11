import { useState } from 'react'
import { api, errorMessage } from '../api.js'
import { formatTime, PRIORITY_LABELS, STATUS_LABELS } from '../tickets.js'

const EVENT_FIELDS = { status: 'Status', priority: 'Priority', assignee: 'Assignee' }

function eventValue(kind, value) {
  if (value === null || value === undefined) return kind === 'assignee' ? 'Unassigned' : '—'
  if (kind === 'assignee') return value.display_name
  return (kind === 'status' ? STATUS_LABELS : PRIORITY_LABELS)[value] ?? value
}

// Ticket Events are system records: rendered as a compact, muted line, never like a Comment.
function TicketEventEntry({ entry }) {
  return (
    <li
      className="timeline-event"
      style={{ color: '#555', fontSize: '0.9em', fontStyle: 'italic', borderLeft: '3px solid #bbb', paddingLeft: '0.5em', margin: '0.5em 0' }}
    >
      ⚙ {entry.actor.display_name} changed {EVENT_FIELDS[entry.kind]} from{' '}
      <strong>{eventValue(entry.kind, entry.old_value)}</strong> to{' '}
      <strong>{eventValue(entry.kind, entry.new_value)}</strong>{' '}
      <time dateTime={entry.created_at}>{formatTime(entry.created_at)}</time>
    </li>
  )
}

function TimelineEntry({ entry }) {
  if (entry.type === 'event') return <TicketEventEntry entry={entry} />
  if (entry.type === 'comment') {
    return (
      <li className="timeline-comment" style={{ border: '1px solid #ddd', borderRadius: 4, padding: '0.5em', margin: '0.5em 0' }}>
        <p>
          <strong>{entry.author.display_name}</strong>{' '}
          <time dateTime={entry.created_at}>{formatTime(entry.created_at)}</time>
        </p>
        <p style={{ whiteSpace: 'pre-wrap' }}>{entry.body}</p>
      </li>
    )
  }
  return null
}

export function Timeline({ entries }) {
  if (entries.length === 0) return <p>Nothing here yet.</p>
  return (
    <ol style={{ listStyle: 'none', padding: 0 }}>
      {entries.map((entry) => <TimelineEntry key={`${entry.type}-${entry.id}`} entry={entry} />)}
    </ol>
  )
}

export function CommentBox({ number, onPosted }) {
  const [body, setBody] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api(`/tickets/${number}/comments`, { method: 'POST', body: { body } })
      setBody('')
      await onPosted()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit}>
      <label>
        Add a Comment
        <br />
        <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={4} cols={60} required />
      </label>
      {error && <p role="alert">{error}</p>}
      <p><button type="submit" disabled={busy || !body.trim()}>Post Comment</button></p>
    </form>
  )
}
