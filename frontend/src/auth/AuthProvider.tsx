import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError, AUTH_EXPIRED_EVENT, getToken, setToken } from '../api/client'
import type { User } from '../api/types'
import { AuthContext, type AuthValue } from './context'

const HOUR = 60 * 60 * 1000

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  // Mirrors the token in localStorage so the UI re-renders when it changes.
  const [token, setTokenState] = useState<string | null>(getToken())

  const logout = useCallback(() => {
    setToken(null)
    setTokenState(null)
    queryClient.clear() // forget the previous user's data
  }, [queryClient])

  // The API client announces expired tokens; log out when it does.
  useEffect(() => {
    window.addEventListener(AUTH_EXPIRED_EVENT, logout)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, logout)
  }, [logout])

  // Keep the login alive: every visit swaps the token for a fresh 15-day one, so you are only logged out
  // after 15 days with no visit at all. Runs on open, when you come back to the tab, and hourly if it stays open.
  const lastRefresh = useRef(0)
  const isLoggedIn = !!token
  useEffect(() => {
    if (!isLoggedIn) return
    let cancelled = false
    async function refresh() {
      if (Date.now() - lastRefresh.current < HOUR) return // at most once an hour is plenty
      lastRefresh.current = Date.now()
      try {
        const { access_token } = await api.refresh()
        if (cancelled) return
        setToken(access_token)
        setTokenState(access_token)
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) logout() // too long away: the login really expired
        else lastRefresh.current = 0 // server or network hiccup: try again next time
      }
    }
    const onVisible = () => { if (document.visibilityState === 'visible') void refresh() }
    void refresh()
    document.addEventListener('visibilitychange', onVisible)
    const timer = setInterval(() => void refresh(), HOUR)
    return () => {
      cancelled = true
      document.removeEventListener('visibilitychange', onVisible)
      clearInterval(timer)
    }
  }, [isLoggedIn, logout])

  // "Who am I?" Runs only when we have a token.
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<User>('/me'), enabled: !!token, retry: false })

  const login = useCallback(
    async (email: string, password: string) => {
      const { access_token } = await api.login(email, password)
      setToken(access_token)
      setTokenState(access_token)
      await queryClient.invalidateQueries({ queryKey: ['me'] })
    },
    [queryClient],
  )

  const signup = useCallback(
    async (email: string, name: string, password: string) => {
      await api.post('/auth/signup', { email, name, password })
      await login(email, password)
    },
    [login],
  )

  const value: AuthValue = {
    user: token ? me.data : undefined,
    isLoggedIn: !!token,
    isLoading: !!token && me.isPending,
    loadError: token ? me.error : null,
    retry: () => void me.refetch(),
    login,
    signup,
    logout,
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
