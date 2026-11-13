/**
 * Zustand Authentication & Operator Session Store.
 * Manages operator login, role detection, session restoration, and logout.
 */

import { create } from 'zustand'
import {
  apiClient,
  getStoredToken,
  getStoredUser,
  setStoredAuth,
  clearStoredAuth,
  type ApiError,
} from '@/lib/api'
import type {
  OperatorUser,
  OperatorRole,
  OperatorLoginResponse,
  OperatorLogoutResponse,
} from '@/types/auth'

interface AuthStore {
  user: OperatorUser | null
  token: string | null
  expiresAt: string | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null
  login: (username: string, password: string, rememberMe?: boolean) => Promise<OperatorUser>
  logout: () => Promise<void>
  checkAuth: () => Promise<boolean>
  clearError: () => void
  hasRole: (roles?: OperatorRole | OperatorRole[]) => boolean
}

export const useAuthStore = create<AuthStore>((set, get) => {
  // Listen for unauthorized events from API client interceptor
  if (typeof window !== 'undefined') {
    window.addEventListener('market_analyzer:unauthorized', () => {
      set({
        user: null,
        token: null,
        expiresAt: null,
        isAuthenticated: false,
        error: 'Your session has expired. Please log in again.',
      })
    })
  }

  const initialToken = typeof window !== 'undefined' ? getStoredToken() : null
  const initialUser = typeof window !== 'undefined' ? getStoredUser<OperatorUser>() : null

  return {
    user: initialUser,
    token: initialToken,
    expiresAt: null,
    isAuthenticated: Boolean(initialToken && initialUser),
    isLoading: false,
    error: null,

    login: async (username: string, password: string, rememberMe: boolean = false) => {
      set({ isLoading: true, error: null })
      try {
        const response = await apiClient.post<OperatorLoginResponse>('/auth/operator/login', {
          username: username.trim(),
          password,
        })

        const { token, operator, expires_at } = response.data

        setStoredAuth(token, operator, rememberMe)

        set({
          token,
          user: operator,
          expiresAt: expires_at,
          isAuthenticated: true,
          isLoading: false,
          error: null,
        })

        return operator
      } catch (err: unknown) {
        const apiErr = err as ApiError
        const errorMessage = apiErr.message || 'Login failed. Please check your credentials.'
        set({
          isLoading: false,
          error: errorMessage,
        })
        throw apiErr
      }
    },

    logout: async () => {
      set({ isLoading: true })
      try {
        // Attempt clean server-side token revocation
        await apiClient.post<OperatorLogoutResponse>('/auth/operator/logout')
      } catch {
        // Ignore network/server errors during logout
      } finally {
        clearStoredAuth()
        set({
          user: null,
          token: null,
          expiresAt: null,
          isAuthenticated: false,
          isLoading: false,
          error: null,
        })
      }
    },

    checkAuth: async () => {
      const token = getStoredToken()
      if (!token) {
        set({ isAuthenticated: false, user: null })
        return false
      }

      set({ isLoading: true })
      try {
        const response = await apiClient.get<OperatorUser>('/auth/operator/me')
        const user = response.data
        set({
          user,
          isAuthenticated: true,
          isLoading: false,
          error: null,
        })
        return true
      } catch {
        clearStoredAuth()
        set({
          user: null,
          token: null,
          isAuthenticated: false,
          isLoading: false,
        })
        return false
      }
    },

    clearError: () => set({ error: null }),

    hasRole: (roles?: OperatorRole | OperatorRole[]) => {
      const currentUser = get().user
      if (!currentUser || !currentUser.is_active) return false
      if (!roles) return currentUser.role === 'ADMIN'
      const allowed = Array.isArray(roles) ? roles : [roles]
      return allowed.includes(currentUser.role)
    },
  }
})
