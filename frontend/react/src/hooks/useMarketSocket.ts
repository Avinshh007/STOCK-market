/**
 * WebSocket hook for real-time streaming market ticks and live candle updates.
 * Implements exponential backoff reconnection, stale-feed detection,
 * duplicate packet rejection, and clean unmount teardown.
 */

import { useState, useEffect, useRef, useCallback } from 'react'
import type { MarketQuote } from '@/types/market'

export type WebSocketStatus = 'CONNECTING' | 'CONNECTED' | 'DISCONNECTED' | 'RECONNECTING'

const WS_URL =
  import.meta.env.VITE_WS_URL || 'ws://127.0.0.1:8000/api/v1/market/ws'

export function useMarketSocket() {
  const [status, setStatus] = useState<WebSocketStatus>('CONNECTING')
  const [quotes, setQuotes] = useState<Record<string, MarketQuote>>({})
  const [lastTickTime, setLastTickTime] = useState<Date | null>(null)
  const [isFeedStale, setIsFeedStale] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  const socketRef = useRef<WebSocket | null>(null)
  const reconnectAttemptRef = useRef<number>(0)
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null)
  const lastPacketSignatureRef = useRef<string>('')
  const staleCheckIntervalRef = useRef<NodeJS.Timeout | null>(null)

  const connect = useCallback(() => {
    // Avoid duplicate connection if already open or connecting
    if (
      socketRef.current &&
      (socketRef.current.readyState === WebSocket.OPEN ||
        socketRef.current.readyState === WebSocket.CONNECTING)
    ) {
      return
    }

    try {
      setStatus(reconnectAttemptRef.current > 0 ? 'RECONNECTING' : 'CONNECTING')
      const ws = new WebSocket(WS_URL)
      socketRef.current = ws

      ws.onopen = () => {
        setStatus('CONNECTED')
        reconnectAttemptRef.current = 0
        setError(null)
      }

      ws.onmessage = (event) => {
        try {
          const raw = event.data
          if (!raw) return

          // Duplicate packet detection
          if (raw === lastPacketSignatureRef.current) {
            return
          }
          lastPacketSignatureRef.current = raw

          const message = JSON.parse(raw)
          const now = new Date()
          setLastTickTime(now)
          setIsFeedStale(false)

          if (message.type === 'SNAPSHOT' && Array.isArray(message.quotes)) {
            const mapped: Record<string, MarketQuote> = {}
            for (const q of message.quotes) {
              if (q.tradingsymbol) {
                mapped[q.tradingsymbol] = q
                mapped[q.instrument_key] = q
              }
            }
            setQuotes((prev) => ({ ...prev, ...mapped }))
          } else if (message.type === 'TICK' && Array.isArray(message.ticks)) {
            const mapped: Record<string, MarketQuote> = {}
            for (const t of message.ticks) {
              if (t.tradingsymbol) {
                mapped[t.tradingsymbol] = t
                mapped[t.instrument_key] = t
              }
            }
            setQuotes((prev) => ({ ...prev, ...mapped }))
          }
        } catch {
          // Ignore malformed JSON ticks
        }
      }

      ws.onerror = () => {
        setError('WebSocket encountered a network error')
      }

      ws.onclose = () => {
        setStatus('DISCONNECTED')
        socketRef.current = null

        // Exponential backoff reconnection: min 1s, max 10s
        const delay = Math.min(1000 * Math.pow(1.5, reconnectAttemptRef.current), 10000)
        reconnectAttemptRef.current += 1
        reconnectTimeoutRef.current = setTimeout(() => {
          connect()
        }, delay)
      }
    } catch (err: unknown) {
      setStatus('DISCONNECTED')
      setError(err instanceof Error ? err.message : 'Failed to connect WebSocket')
    }
  }, [])

  useEffect(() => {
    connect()

    // Stale feed detection: check every 3 seconds
    staleCheckIntervalRef.current = setInterval(() => {
      setLastTickTime((curr) => {
        if (curr) {
          const ageSeconds = (Date.now() - curr.getTime()) / 1000
          if (ageSeconds > 15) {
            setIsFeedStale(true)
          }
        }
        return curr
      })
    }, 3000)

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current)
      }
      if (staleCheckIntervalRef.current) {
        clearInterval(staleCheckIntervalRef.current)
      }
      if (socketRef.current) {
        socketRef.current.close()
        socketRef.current = null
      }
    }
  }, [connect])

  return {
    status,
    quotes,
    lastTickTime,
    isFeedStale,
    error,
    reconnect: connect,
  }
}
