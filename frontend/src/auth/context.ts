import { createContext } from 'react'
import type { User } from '../api/types'

export interface AuthValue {
  user: User | undefined
  isLoggedIn: boolean
  isLoading: boolean
  loadError: Error | null
  retry: () => void
  login: (email: string, password: string) => Promise<void>
  signup: (email: string, name: string, password: string) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthValue | null>(null)
