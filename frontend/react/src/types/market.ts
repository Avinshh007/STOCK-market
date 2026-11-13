/**
 * Type definitions for Market Data, Quotes, Technicals, Bias, Global Cues, and Alerts.
 */

export interface MarketQuote {
  instrument_key: string
  tradingsymbol: string
  last_price: number
  change: number
  change_percent: number
  open?: number
  high?: number
  low?: number
  close?: number
  volume?: number
  tick_size?: number
  is_simulated?: boolean
  timestamp: string
}

export interface FactorBreakdown {
  factor_name?: string
  display_name?: string
  score: number
  weight?: number
  raw_weight?: number
  normalized_weight?: number
  weighted_contribution?: number
  confidence?: number
  freshness?: string
  is_available?: boolean
  supporting_observations?: string[]
  conflicting_observations?: string[]
  metrics?: Record<string, unknown>
}

export interface ScenarioDetail {
  scenario_type?: string
  title?: string
  trigger_conditions?: string[]
  confirmation_requirements?: string[]
  breakout_level?: number | null
  breakdown_level?: number | null
  range_bounds?: { lower_bound?: number; upper_bound?: number } | null
  invalidating_conditions?: string[]
}

export interface MarketBiasData {
  symbol: string
  combined_score: number
  bias_classification: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | string
  heuristic_conviction: number | string
  coverage_pct: number
  factors?: FactorBreakdown[] | Record<string, FactorBreakdown>
  factor_breakdown?: Record<string, FactorBreakdown>
  multi_timeframe_analysis?: Record<string, unknown>
  scenarios?: Record<string, ScenarioDetail> | {
    primary_scenario?: string
    trigger_level?: number
    invalidation_level?: number
    description?: string
  }
  bullish_evidence?: string[]
  bearish_evidence?: string[]
  heuristic_disclaimer?: string
  is_simulated?: boolean
  data_provenance?: string
  disclaimer?: string
  evaluation_timestamp?: string
}

export interface GlobalInstrument {
  symbol: string
  display_name: string
  category: string
  price: number
  change: number
  change_pct: number
  freshness: string
  data_source: string
  is_simulated: boolean
  status_label?: string
  market_timestamp?: string
}

export interface GlobalMarketSummary {
  us_indices: GlobalInstrument[]
  commodities: GlobalInstrument[]
  currencies: GlobalInstrument[]
  volatility: GlobalInstrument[]
  gift_nifty: GlobalInstrument
  generated_at: string
  disclaimer: string
}

export interface InstitutionalFlows {
  latest_trading_date: string
  latest_fii_net: number
  latest_dii_net: number
  latest_combined_net: number
  fii_trend: string
  dii_trend: string
  flow_divergence: string
  is_simulated: boolean
  timestamp: string
}

export interface NewsArticleItem {
  id: number
  article_id: string
  title: string
  source_name: string
  published_at: string
  sentiment_label: 'BULLISH' | 'BEARISH' | 'NEUTRAL'
  sentiment_score: number
  impact_rating: 'HIGH' | 'MEDIUM' | 'LOW'
  event_category?: string
  url?: string
}

export interface NewsSentimentSummary {
  market_sentiment_index: number
  sentiment_verdict: string
  bullish_pct: number
  bearish_pct: number
  neutral_pct: number
  total_articles_analyzed: number
  high_impact_news_count: number
  label?: string
  timestamp: string
}

export interface AlertEventItem {
  id: number
  alert_id: string
  symbol: string
  category: string
  trigger_type: string
  severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'INFO'
  state: string
  trigger_description: string
  reference_price?: number
  detection_timestamp: string
  data_provenance?: string
  is_simulated?: boolean
}

export interface PaperPositionItem {
  position_id: string
  symbol: string
  direction: 'BUY' | 'SELL'
  quantity: number
  entry_price: number
  current_market_price: number
  unrealized_pnl: number
  return_pct: number
  current_exposure: number
  status: string
  created_at: string
}

export interface RiskLimitUsage {
  session_date: string
  current_total_exposure: number
  current_open_positions_count: number
  simulated_realized_pnl: number
  simulated_unrealized_pnl: number
  remaining_daily_loss_allowance: number
  is_loss_limit_reached: boolean
}

export interface SystemMonitoringDashboard {
  timestamp: string
  overall_status: 'OPERATIONAL' | 'DEGRADED' | 'CRITICAL'
  backend: {
    version: string
    environment: string
    host: string
    port: number
    status: string
  }
  database: {
    status: string
    journal_mode: string
    foreign_keys: boolean
    latency_ms: number
    size_mb: number
    wal_exists: boolean
  }
  scheduler: {
    is_running: boolean
    is_paused: boolean
    market_session_open: boolean
    registered_jobs_count: number
    jobs: Array<{
      job_id: string
      job_name: string
      trigger_type: string
      schedule_description: string
      is_enabled: boolean
      last_status?: string
      last_run_time?: string
      next_run_time?: string
      execution_count: number
    }>
  }
  data_freshness: {
    status: string
    provenance: string
    last_candle_timestamp?: string
  }
  failed_jobs_24h: number
  recent_failed_jobs: Array<{
    job_id: string
    job_name: string
    started_at?: string
    error_message?: string
  }>
  api_errors_24h: number
  database_backups: {
    total_backups: number
    latest_backup_filename?: string
    latest_backup_created_at?: string
    latest_backup_size_mb?: number
  }
  risk_and_safety: {
    trading_system_enabled: boolean
    kill_switch_active: boolean
    max_total_exposure: number
    current_total_exposure: number
    exposure_utilization_pct: number
  }
  warnings: string[]
}
