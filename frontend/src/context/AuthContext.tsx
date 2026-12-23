import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { UserResponse } from '../types/api'

const TOKEN_STORAGE_KEY = 'edu_copilot_access_token'

interface AuthContextValue {
  token: string | null
  user: UserResponse | null
  isAuthenticated: boolean
  isHydrating: boolean
  login: (email: string, password: string) => Promise<UserResponse>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

function readStoredToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

function writeStoredToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token)
    } else {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    }
  } catch {
    // Ignore storage access errors in restricted browsing contexts.
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => readStoredToken())
  const [user, setUser] = useState<UserResponse | null>(null)
  const [isHydrating, setIsHydrating] = useState<boolean>(() => Boolean(readStoredToken()))

  const clearAuth = useCallback(() => {
    apiClient.setToken(null)
    writeStoredToken(null)
    setToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    const initialToken = readStoredToken()
    if (!initialToken) {
      apiClient.setToken(null)
      setIsHydrating(false)
      return
    }

    let cancelled = false
    apiClient.setToken(initialToken)
    setIsHydrating(true)

    apiClient
      .me()
      .then((profile) => {
        if (!cancelled) {
          setToken(initialToken)
          setUser(profile)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          if (error instanceof ApiError && error.status === 401) {
            clearAuth()
          } else {
            clearAuth()
          }
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsHydrating(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [clearAuth])

  const login = useCallback(async (email: string, password: string): Promise<UserResponse> => {
    const response = await apiClient.login({ email: email.trim(), password })
    apiClient.setToken(response.access_token)
    writeStoredToken(response.access_token)
    setToken(response.access_token)
    setUser(response.user)
    return response.user
  }, [])

  const logout = useCallback(() => {
    clearAuth()
  }, [clearAuth])

  const value = useMemo<AuthContextValue>(
    () => ({
      token,
      user,
      isAuthenticated: Boolean(token && user),
      isHydrating,
      login,
      logout,
    }),
    [token, user, isHydrating, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider.')
  }
  return ctx
}
