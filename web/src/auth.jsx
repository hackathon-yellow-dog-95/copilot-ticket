import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, ApiError } from './api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  // undefined = still checking, null = signed out
  const [user, setUser] = useState(undefined)

  const refresh = useCallback(async () => {
    try {
      setUser(await api('/auth/me'))
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setUser(null)
      else throw err
    }
  }, [])

  useEffect(() => {
    refresh().catch(() => setUser(null))
  }, [refresh])

  const signIn = async (email, password) => setUser(await api('/auth/login', { method: 'POST', body: { email, password } }))
  const signOut = async () => {
    await api('/auth/logout', { method: 'POST' })
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, signIn, signOut, refresh }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}

export const ROLE_LABELS = { customer: 'Customer', agent: 'Agent' }
