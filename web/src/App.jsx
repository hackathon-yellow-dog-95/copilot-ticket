import { useEffect, useState } from 'react'

export default function App() {
  const [health, setHealth] = useState('checking…')

  useEffect(() => {
    fetch('/api/health')
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then((body) => setHealth(`API ${body.status}, database ${body.database}`))
      .catch(() => setHealth('API unreachable'))
  }, [])

  return (
    <main>
      <h1>Helpdesk</h1>
      <p data-testid="health">{health}</p>
    </main>
  )
}
