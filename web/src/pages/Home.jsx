import { ROLE_LABELS, useAuth } from '../auth.jsx'

export default function Home() {
  const { user } = useAuth()
  return (
    <section>
      <h2>Welcome, {user.display_name}</h2>
      <p>You are signed in as a {ROLE_LABELS[user.role]}.</p>
    </section>
  )
}
