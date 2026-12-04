import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { getProfile, login as loginRequest, setAccessToken, setUnauthorizedHandler, type AuthUser } from './api'

type AuthContextValue = {
  user: AuthUser | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)

  function logout() {
    setAccessToken(null)
    setUser(null)
  }

  useEffect(() => {
    setUnauthorizedHandler(logout)
    return () => setUnauthorizedHandler(null)
  }, [])

  async function login(username: string, password: string) {
    const token = await loginRequest(username, password)
    setAccessToken(token)
    try {
      const profile = await getProfile()
      setUser(profile)
    } catch (error) {
      logout()
      throw error
    }
  }

  return <AuthContext.Provider value={{ user, login, logout }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
