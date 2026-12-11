import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, errorMessage } from '../api.js'
import { useAuth } from '../auth.jsx'

export default function Register() {
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ email: '', display_name: '', password: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api('/auth/register', { method: 'POST', body: form })
      await signIn(form.email, form.password)
      navigate('/')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} aria-label="Register">
      <h2>Register</h2>
      <label>
        Email
        <input type="email" value={form.email} onChange={set('email')} autoComplete="email" required />
      </label>
      <label>
        Display name
        <input value={form.display_name} onChange={set('display_name')} autoComplete="name" required />
      </label>
      <label>
        Password
        <input type="password" value={form.password} onChange={set('password')} autoComplete="new-password" minLength={8} required />
      </label>
      {error && <p role="alert">{error}</p>}
      <button type="submit" disabled={busy}>Register</button>
      <p>
        Already registered? <Link to="/sign-in">Sign in</Link>
      </p>
    </form>
  )
}
