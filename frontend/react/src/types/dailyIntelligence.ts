/**
 * Type definitions for Daily Intelligence & Automation Operations (Modules 17 & 18).
 * Mirrors backend/app/schemas/operations.py
 */

export interface GlobalCuesPayload {
  overall_sentiment?: string
  composite_score?: number
  risk_environment?: string
  gift_nifty?: {
    symbol?: string
    price?: number
    change?: number
    change_pct?: number
    status?: string
    gap_type?: string
    gap_points?: number
  }
  asset_biases?: Record<string, string>
  institutional_flows?: {
    fii_net?: number
    dii_net?: number
    combined_net?: number
    trend?: string
  }
  supporting?: string[]
  conflicting?: string[]
}

export interface NewsSummaryPayload {
  market_sentiment_index?: number
  sentiment_verdict?: string
  top_headlines?: Array<{
    title: string
    source: string
    sentiment: string
    impact: string
  }>
}

export interface InstrumentAnalysisItem {
  symbol: string
  bias_classification?: string
  combined_score?: number
  conviction?: number
  current_price?: number
  pivots?: {
    pivot: number
    r1: number
    r2: number
    r3?: number
    s1: number
    s2: number
    s3?: number
  }
  key_levels?: Array<{
    level_type: string
    price: number
    strength?: string
  }>
  scenarios?: Record<string, unknown>
}

export interface StructuredBriefPayload {
  session_date: string
  headline: string
  global_cues?: GlobalCuesPayload
  news_summary?: NewsSummaryPayload
  instrument_analysis?: Record<string, InstrumentAnalysisItem>
  instruments?: Record<string, unknown>
  institutional_flows?: Record<string, unknown>
  alert_lifecycle_stats?: Record<string, unknown>
  warnings?: string[]
  provenance: string
  generated_at: string
}

export interface DailyMarketReportResponse {
  id: number
  report_id: string
  session_date: string
  report_type: 'MORNING_BRIEF' | 'EOD_SUMMARY' | string
  headline: string
  content_markdown: string
  structured_payload: StructuredBriefPayload
  provenance: string
  symbols: string[]
  generated_at: string
  operator?: string | null
}

export interface IntradayMonitorStatusResponse {
  timestamp: string
  session_open: boolean
  session_message: string
  feed_connected: boolean
  data_freshness_status: string
  provenance: string
  symbols_monitored: string[]
  alerts_evaluated_count: number
  alerts_dispatched_count: number
  alerts_expired_count: number
  proposals_assessed_count: number
  proposals_approved_count: number
  journal_entries_logged: number
  last_cycle_duration_ms: number
  health_warnings: string[]
}

export interface SchedulerJobItem {
  job_id: string
  name: string
  trigger_type: string
  interval_seconds?: number | null
  next_run_time?: string | null
  is_paused: boolean
}

export interface SchedulerJobExecutionLogResponse {
  id: number
  execution_id: string
  job_id: string
  job_name: string
  status: 'SUCCESS' | 'FAILED' | 'RUNNING' | string
  triggered_by: string
  started_at: string
  completed_at?: string | null
  duration_ms?: number | null
  items_processed: number
  result_summary?: Record<string, unknown> | null
  error_message?: string | null
  worker_id?: string | null
}
