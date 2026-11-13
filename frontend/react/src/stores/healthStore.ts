/**
 * Backend Connectivity & Health State Store.
 * Periodically polls /api/v1/health with controlled single-instance interval,
 * measuring latency and connection state.
 */

import { create } from 'zustand'
import axios from 'axios'
import { API_BASE_URL } from '@/lib/api'

export type HealthStatus = 'CONNECTED' | 'DISCONNECTED' | 'CHECKING'

interface BackendHealthState {
  status: HealthStatus
  latencyMs: number | null
  lastChecked: Date | null
  version: string | null
  environment: string | null
  errorMessage: string | null
  checkHealth: () => Promise<boolean>
  startPolling: (intervalMs?: number) => () => void
}

let pollingIntervalId: NodeJS.Timeout | null = null

export const useHealthStore = create<BackendHealthState>((set, get) => ({
  status: 'CHECKING',
  latencyMs: null,
  lastChecked: null,
  version: null,
  environment: null,
  errorMessage: null,

  checkHealth: async () => {
    const start = performance.now()
    try {
      // Use clean unauthenticated instance to avoid triggering auth interceptors
      const response = await axios.get(`${API_BASE_URL.replace('/api/v1', '')}/api/v1/health`, {
        timeout: 4000,
      })
      const latency = Math.round(performance.now() - start)

      if (response.status === 200 && response.data?.status === 'healthy') {
        set({
          status: 'CONNECTED',
          latencyMs: latency,
          lastChecked: new Date(),
          version: response.data.version || '0.1.0',
          environment: response.data.environment || 'development',
          errorMessage: null,
        })
        return true
      } else {
        set({
          status: 'DISCONNECTED',
          latencyMs: latency,
          lastChecked: new Date(),
          errorMessage: 'Unhealthy response from backend',
        })
        return false
      }
    } catch (err: unknown) {
      set({
        status: 'DISCONNECTED',
        latencyMs: null,
        lastChecked: new Date(),
        errorMessage: err instanceof Error ? err.message : 'Backend unreachable',
      })
      return false
    }
  },

  startPolling: (intervalMs: number = 15000) => {
    // Immediate initial check
    get().checkHealth()

    if (!pollingIntervalId) {
      pollingIntervalId = setInterval(() => {
        get().checkHealth()
      }, intervalMs)
    }

    // Cleanup function
    return () => {
      if (pollingIntervalId) {
        clearInterval(pollingIntervalId)
        pollingIntervalId = null
      }
    }
  },
}))
