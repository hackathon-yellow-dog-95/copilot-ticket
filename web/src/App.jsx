import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, ROLE_LABELS, useAuth } from './auth.jsx'
import Home from './pages/Home.jsx'
import Register from './pages/Register.jsx'
import SignIn from './pages/SignIn.jsx'
import Users from './pages/Users.jsx'

function Header() {
  const { user, signOut } = useAuth()
  return (
    <header>
      <h1>Helpdesk</h1>
      {user && (
        <nav>
          <Link to="/">Home</Link>
          {user.role === 'agent' && <> · <Link to="/users">Users</Link></>}
        </nav>
      )}
      {user && (
        <p data-testid="current-user">
          Signed in as <strong>{user.display_name}</strong> ({user.email}) · {ROLE_LABELS[user.role]}{' '}
          <button type="button" onClick={signOut}>Sign out</button>
        </p>
      )}
    </header>
  )
}

// Routes for signed-in Users; anyone else is sent to sign in.
function RequireUser({ children }) {
  const { user } = useAuth()
  if (user === undefined) return <p>Loading…</p>
  return user ? children : <Navigate to="/sign-in" replace />
}

// Agent-only routes; Customers are sent home.
function RequireAgent({ children }) {
  const { user } = useAuth()
  if (user === undefined) return <p>Loading…</p>
  if (!user) return <Navigate to="/sign-in" replace />
  return user.role === 'agent' ? children : <Navigate to="/" replace />
}

// Sign-in and register pages are only for signed-out visitors.
function RequireSignedOut({ children }) {
  const { user } = useAuth()
  if (user === undefined) return <p>Loading…</p>
  return user ? <Navigate to="/" replace /> : children
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Header />
        <main>
          <Routes>
            <Route path="/sign-in" element={<RequireSignedOut><SignIn /></RequireSignedOut>} />
            <Route path="/register" element={<RequireSignedOut><Register /></RequireSignedOut>} />
            <Route path="/" element={<RequireUser><Home /></RequireUser>} />
            <Route path="/users" element={<RequireAgent><Users /></RequireAgent>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </AuthProvider>
    </BrowserRouter>
  )
}
