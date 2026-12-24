import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { UserResponse } from '../types/api'
import { AuthContext } from './auth-context'
import type { AuthContextValue } from './auth-context'

const TOKEN_STORAGE_KEY = 'edu_copilot_access_token'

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
      return
    }

    let cancelled = false
    apiClient.setToken(initialToken)

    apiClient
      .me()
      .then((profile) => {
        if (!cancelled) {
          setUser(profile)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled && error instanceof ApiError && error.status === 401) {
          clearAuth()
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
