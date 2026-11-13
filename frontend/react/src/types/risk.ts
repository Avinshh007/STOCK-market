/**
 * Type definitions for Independent Risk Management & Safety Guardrails (Module 16).
 * Mirrors backend/app/schemas/risk.py
 */

export interface RiskProfileItem {
  id?: number | null
  profile_name: string
  simulated_capital: number
  risk_per_trade_pct: number
  max_daily_loss_pct: number
  max_open_positions: number
  min_reward_to_risk: number
  max_consecutive_losses: number
  loss_cooldown_minutes: number
  max_position_exposure_pct: number
  max_total_exposure_pct: number
  max_spread_bps: number
  min_daily_volume: number
  permitted_hours_start_utc: string
  permitted_hours_end_utc: string
  event_blackout_minutes: number
  is_active: boolean
  created_at?: string | null
  updated_at?: string | null
}

export interface RiskLimitUsageResponse {
  session_date: string
  simulated_realized_pnl: number
  simulated_unrealized_pnl: number
  total_trades_count: number
  losing_trades_count: number
  consecutive_losses: number
  current_open_positions_count: number
  current_total_exposure: number
  is_loss_limit_reached: boolean
  is_lockout_active: boolean
  lockout_until?: string | null
  remaining_daily_loss_allowance: number
  updated_at: string
}

export interface SafetyControlStatusResponse {
  is_kill_switch_active: boolean
  pause_all_alerts: boolean
  pause_opportunity_alerts: boolean
  pause_risk_assessment: boolean
  auto_lockout_active: boolean
  last_tripped_at?: string | null
  tripped_by?: string | null
  trip_reason?: string | null
  updated_at: string
}

export interface RiskAssessmentResponse {
  assessment_id: string
  symbol: string
  market_segment: string
  direction: string
  proposed_entry_price: number
  stop_loss_price: number
  target_price: number
  calculated_quantity: number
  lot_size: number
  max_monetary_loss: number
  reward_to_risk_ratio: number
  estimated_costs: number
  estimated_slippage: number
  current_simulated_exposure: number
  remaining_daily_risk_allowance: number
  gate_decision: string
  rejection_reasons: string[]
  is_approved: boolean
  data_provenance: string
  is_simulated: boolean
  assessed_at: string
  disclaimer: string
}

export interface RiskStatusResponse {
  module_16_status: string
  active_profile_name: string
  is_kill_switch_active: boolean
  is_lockout_active: boolean
  daily_loss_limit_reached: boolean
  current_open_positions: number
  max_open_positions_allowed: number
  daily_simulated_pnl: number
  remaining_daily_risk_budget: number
  timestamp: string
}
