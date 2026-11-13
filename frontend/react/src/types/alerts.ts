/**
 * Type definitions for Alerts & Opportunity Engine (Module 15).
 * Mirrors backend/app/schemas/alerts.py
 */

export interface AlertRuleItem {
  id?: number | null
  rule_name: string
  category: string
  trigger_type: string
  symbol: string
  timeframe: string
  conditions_json: string
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | string
  cooldown_minutes: number
  is_enabled: boolean
  description?: string | null
}

export interface AlertEventItem {
  id?: number | null
  alert_id: string
  rule_id?: number | null
  fingerprint: string
  symbol: string
  category: string
  trigger_type: string
  direction?: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | string | null
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL' | string
  state: 'DETECTED' | 'PENDING_CONFIRMATION' | 'CONFIRMED_ALERT' | 'ACKNOWLEDGED' | 'SNOOZED' | 'INVALIDATED' | 'RESOLVED' | 'EXPIRED' | string
  trigger_description: string
  reference_price: number
  market_timestamp: string
  detection_timestamp: string
  indicator_values: Record<string, unknown>
  supporting_evidence: string[]
  invalidation_condition?: string | null
  confidence_label: string
  data_provenance: string
  is_simulated: boolean
  snoozed_until?: string | null
  expires_at?: string | null
  created_at: string
  updated_at: string
}

export interface AlertListResponse {
  total_count: number
  page: number
  page_size: number
  alerts: AlertEventItem[]
}

export interface AlertStatsResponse {
  total_alerts_generated: number
  active_confirmed_alerts: number
  pending_confirmation_alerts: number
  acknowledged_alerts: number
  snoozed_alerts: number
  invalidated_alerts: number
  resolved_alerts: number
  expired_alerts: number
  alerts_by_category: Record<string, number>
  alerts_by_severity: Record<string, number>
}

export interface AlertStatusResponse {
  module_15_status: string
  is_scanning_enabled: boolean
  total_rules_registered: number
  active_rules_count: number
  last_scan_timestamp?: string | null
  feed_connection_status: string
  data_quality_status: string
  cooldown_suppression_active: boolean
  disclaimer: string
  timestamp: string
}

export interface AlertSchedulerStatusResponse {
  is_running: boolean
  is_paused: boolean
  job_id: string
  interval_seconds: number
  target_symbols: string[]
  execution_count: number
  next_run_time?: string | null
  last_successful_run?: string | null
  last_failed_run?: string | null
  last_error?: string | null
  total_alerts_dispatched: number
  total_alerts_expired: number
  market_session_open?: boolean
  market_session_message?: string
}

export interface SchedulerTriggerResponse {
  status: string
  timestamp: string
  alerts_dispatched: number
  alerts_expired: number
  session_open: boolean
  message: string
  error?: string | null
}
