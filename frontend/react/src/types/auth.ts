/**
 * Type definitions for Operator Authentication and Role-Based Access Control.
 */

export type OperatorRole = 'ADMIN' | 'OPERATOR' | 'VIEWER'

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
