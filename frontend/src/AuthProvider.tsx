import { useEffect, useState, type ReactNode } from 'react'
import { AuthContext } from './AuthContext'
import { cancelPendingRequests, djangoLogout, getCurrentUser, login as requestLogin, register as requestRegister, setAccessToken, setUnauthorizedHandler } from './api'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<import('./api').AuthUser | null>(null)
  const [ready, setReady] = useState(import.meta.env.MODE === 'fastapi')

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null))
    if (import.meta.env.MODE !== 'fastapi') {
      void getCurrentUser().then(setUser).catch(() => setUser(null)).finally(() => setReady(true))
    }
    return () => setUnauthorizedHandler(null)
  }, [])

  async function login(username: string, password: string): Promise<void> {
    if (import.meta.env.MODE !== 'fastapi') return
    const tokenResponse = await requestLogin(username, password)
    setAccessToken(tokenResponse.access_token)
    try {
      setUser(await getCurrentUser())
    } catch (error) {
      setAccessToken(null)
      throw error
    }
  }

  async function register(username: string, password: string): Promise<void> {
    if (import.meta.env.MODE !== 'fastapi') return
    await requestRegister(username, password)
  }

  async function logout(): Promise<void> {
    cancelPendingRequests()
    setAccessToken(null)
    try {
      if (import.meta.env.MODE !== 'fastapi') await djangoLogout()
    } finally {
      setUser(null)
    }
  }

  return <AuthContext.Provider value={{ user, ready, login, register, logout }}>{children}</AuthContext.Provider>
}