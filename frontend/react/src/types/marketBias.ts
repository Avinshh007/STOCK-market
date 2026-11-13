/**
 * Type definitions for Multi-Factor Market Bias Engine (Module 12).
 * Matches backend schemas in backend/app/schemas/market_bias.py
 */

export interface FactorResultItem {
  factor_name: string
  display_name: string
  score: number // -100 to +100
  raw_weight: number
  normalized_weight: number
  weighted_contribution: number
  confidence: number
  freshness: string
  is_available: boolean
  supporting_observations: string[]
  conflicting_observations: string[]
  missing_reason?: string | null
  metrics: Record<string, unknown>
  provenance: string
  correlation_cluster: string
  overlap_notes?: string | null
}

export interface TimeframeBiasItem {
  timeframe: string
  score: number
  bias: string
  conviction: number
  summary: string
  trend_alignment: string
}

export interface MarketScenarioItem {
  scenario_type: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | string
  title: string
  trigger_conditions: string[]
  confirmation_requirements: string[]
  breakout_level?: number | null
  breakdown_level?: number | null
  range_bounds?: { upper?: number; lower?: number } | null
  invalidating_conditions: string[]
}

export interface MarketBiasEvaluationResponse {
  id?: number | null
  symbol: string
  instrument_key: string
  reference_price: number
  market_session: string
  combined_score: number
  bias_classification: string
  heuristic_conviction: number
  coverage_pct: number
  factors: FactorResultItem[]
  factor_breakdown: Record<string, number>
  multi_timeframe_analysis: TimeframeBiasItem[]
  htf_ltf_alignment: string
  trend_exhaustion_warning?: string | null
  support_resistance_proximity: Record<string, unknown>
  scenarios: Record<string, MarketScenarioItem>
  bullish_evidence: string[]
  bearish_evidence: string[]
  conflicting_evidence: string[]
  stale_warnings: string[]
  is_simulated: boolean
  data_provenance: string
  correlation_summary?: string | null
  config_version: string
  disclaimer: string
  evaluation_timestamp: string
}

export interface BiasSystemStatusResponse {
  module_12_status: string
  supported_instruments: string[]
  active_config_version: string
  total_evaluations: number
  last_evaluation_timestamp?: string | null
  freshness_verdict: string
  timestamp: string
}
