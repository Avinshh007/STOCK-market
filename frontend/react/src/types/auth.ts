/**
 * Type definitions for Administrator Authentication and Access Control.
 * Single Role Architecture: ADMIN.
 */

export type OperatorRole = 'ADMIN'

export interface OperatorUser {
  id: number
  username: string
  role: OperatorRole
  is_active: boolean
  created_at: string
}

export interface OperatorLoginResponse {
  token: string
  token_type: string
  expires_at: string
  operator: OperatorUser
}

export interface OperatorLogoutResponse {
  message: string
  revoked_token_prefix: string
}

export interface AuthState {
  user: OperatorUser | null
  token: string | null
  expiresAt: string | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null
}
