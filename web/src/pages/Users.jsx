import { useCallback, useEffect, useState } from 'react'
import { api, errorMessage } from '../api.js'
import { ROLE_LABELS, useAuth } from '../auth.jsx'

export default function Users() {
  const { user: me } = useAuth()
  const [users, setUsers] = useState(null)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    try {
      setUsers(await api('/users'))
    } catch (err) {
      setError(errorMessage(err))
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const change = async (id, body) => {
    setError(null)
    try {
      const updated = await api(`/users/${id}`, { method: 'PATCH', body })
      setUsers((list) => list.map((u) => (u.id === id ? updated : u)))
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  if (users === null) return error ? <p role="alert">{error}</p> : <p>Loading…</p>

  return (
    <section>
      <h2>Users</h2>
      {error && <p role="alert">{error}</p>}
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Email</th>
            <th>Role</th>
            <th>Deactivated</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => {
            const isMe = u.id === me.id
            return (
              <tr key={u.id}>
                <td>{u.display_name}{isMe && ' (you)'}</td>
                <td>{u.email}</td>
                <td>{ROLE_LABELS[u.role]}</td>
                <td>{u.deactivated ? 'Deactivated' : 'No'}</td>
                <td>
                  {u.role === 'customer' ? (
                    <button type="button" onClick={() => change(u.id, { role: 'agent' })}>Promote to Agent</button>
                  ) : (
                    <button type="button" disabled={isMe} onClick={() => change(u.id, { role: 'customer' })}>
                      Demote to Customer
                    </button>
                  )}{' '}
                  {u.deactivated ? (
                    <button type="button" onClick={() => change(u.id, { deactivated: false })}>Reactivate</button>
                  ) : (
                    <button type="button" disabled={isMe} onClick={() => change(u.id, { deactivated: true })}>
                      Deactivate
                    </button>
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
