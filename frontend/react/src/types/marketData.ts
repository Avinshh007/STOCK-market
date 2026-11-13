/**
 * Type definitions for Market Data & Candlestick module.
 */

export interface CandleItem {
  instrument_key: string
  timeframe: string
  timestamp: string
  open: number
  high: number
  low: number
  close: number
  volume: number
  open_interest?: number | null
  is_simulated: boolean
  source: string
}

export interface CandlesResponse {
  instrument_key: string
  timeframe: string
  total_candles: number
  page: number
  page_size: number
  total_pages: number
  is_simulated: boolean
  label: string
  candles: CandleItem[]
}

export interface DataQualityLog {
  id: number
  instrument_key: string
  timeframe?: string | null
  timestamp?: string | null
  anomaly_type: string
  severity: string
  details: string
  action_taken: string
  created_at: string
}

export interface DataQualitySummary {
  total_anomalies: number
  anomalies_by_type: Record<string, number>
  freshness_status: string
  is_feed_stale: boolean
  recent_logs: DataQualityLog[]
}

export interface MarketFeedStatus {
  is_simulating: boolean
  connection_status: string
  active_instruments: string[]
  last_tick_at?: string | null
  error_count: number
  last_error?: string | null
  is_stale: boolean
  stale_seconds: number
  feed_provider: string
  is_simulated: boolean
}

export interface LatestQuote {
  instrument_key: string
  tradingsymbol: string
  last_price: number
  change: number
  change_percent: number
  open: number
  high: number
  low: number
  close: number
  volume: number
  timestamp: string
  is_simulated: boolean
  source: string
}

export interface SimulationControlResponse {
  success: boolean
  message: string
  is_simulating: boolean
  connection_status: string
}
