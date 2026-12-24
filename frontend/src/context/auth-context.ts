import { createContext } from 'react'
import type { UserResponse } from '../types/api'

export interface AuthContextValue {
  token: string | null
  user: UserResponse | null
  isAuthenticated: boolean
  isHydrating: boolean
  login: (email: string, password: string) => Promise<UserResponse>
  logout: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
