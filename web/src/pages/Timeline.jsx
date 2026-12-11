import { useState } from 'react'
import { api, errorMessage } from '../api.js'
import { formatTime } from '../tickets.js'

// Each entry has a `type`; Ticket Events (type "event") will get their own, visibly different, rendering.
function TimelineEntry({ entry }) {
  if (entry.type === 'comment') {
    return (
      <li className="timeline-comment">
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
  if (entries.length === 0) return <p>No Comments yet.</p>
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
