/**
 * Type definitions for Options Analytics, Greeks, Open Interest & Derivatives Intelligence.
 * Strictly reflects backend schemas in backend/app/schemas/options.py
 */

export type OptionType = 'CE' | 'PE'
export type Moneyness = 'ITM' | 'ATM' | 'OTM'
export type BuildupType = 'LONG_BUILDUP' | 'SHORT_BUILDUP' | 'SHORT_COVERING' | 'LONG_UNWINDING' | 'NEUTRAL' | string

export interface OptionStrikeItem {
  strike: number
  option_type: OptionType
  instrument_key: string
  ltp: number
  open_interest: number
  underlying_quantity: number
  change_oi: number
  volume: number
  iv?: number | null
  bid_price?: number | null
  ask_price?: number | null
  buildup: BuildupType
  buildup_description: string
  moneyness: Moneyness
  strike_distance: number
  strike_distance_pct: number
  delta?: number | null
  gamma?: number | null
  theta?: number | null
  vega?: number | null
  rho?: number | null
  theoretical_price?: number | null
}

export interface OptionChainRow {
  strike: number
  is_atm: boolean
  call: OptionStrikeItem
  put: OptionStrikeItem
}

export interface OptionChainResponse {
  underlying_key: string
  underlying_symbol: string
  underlying_price: number
  expiry: string
  days_to_expiry: number
  lot_size: number
  tick_size: number
  freeze_quantity?: number | null
  strike_step: number
  settlement_type: string
  spec_source: string
  timestamp: string
  is_simulated: boolean
  label: string
  spread_model: string
  atm_strike: number
  max_pain: number
  pcr_oi?: number | null
  pcr_volume?: number | null
  total_call_oi: number
  total_put_oi: number
  total_call_volume: number
  total_put_volume: number
  call_wall_strike: number
  put_wall_strike: number
  chain: OptionChainRow[]
}

export interface PCRTrendPoint {
  timestamp: string
  pcr_oi: number
  pcr_volume: number
  spot_price: number
}

export interface PCRResponse {
  underlying_key: string
  underlying_symbol: string
  expiry: string
  pcr_oi?: number | null
  pcr_volume?: number | null
  total_call_oi: number
  total_put_oi: number
  total_call_volume: number
  total_put_volume: number
  interpretation: string
  oversold_threshold: number
  overbought_threshold: number
  nature_of_signal: string
  pcr_trend: PCRTrendPoint[]
  is_simulated: boolean
  label: string
}

export interface MaxPainPayoutItem {
  strike: number
  call_contracts_itm: number
  put_contracts_itm: number
  call_quantity_itm: number
  put_quantity_itm: number
  call_loss: number
  put_loss: number
  total_loss: number
}

export interface MaxPainResponse {
  underlying_key: string
  underlying_symbol: string
  underlying_price: number
  expiry: string
  max_pain_strike: number
  min_total_payout: number
  lot_size: number
  calculation_type: string
  methodology: string
  payout_table: MaxPainPayoutItem[]
  is_simulated: boolean
  label: string
}

export interface OIStrikeItem {
  strike: number
  call_oi: number
  put_oi: number
  call_chg_oi: number
  put_chg_oi: number
  call_volume: number
  put_volume: number
  call_buildup: string
  put_buildup: string
}

export interface OIAnalysisResponse {
  underlying_key: string
  underlying_symbol: string
  underlying_price: number
  expiry: string
  is_simulated: boolean
  label: string
  call_wall_strike: number
  call_wall_oi: number
  put_wall_strike: number
  put_wall_oi: number
  oi_concentration_top3_pct: number
  strikes_oi: OIStrikeItem[]
  buildup_summary: Record<string, number>
}

export interface IVSkewItem {
  strike: number
  call_iv?: number | null
  put_iv?: number | null
  moneyness: string
}

export interface IVAnalysisResponse {
  underlying_key: string
  underlying_symbol: string
  underlying_price: number
  expiry: string
  atm_strike: number
  atm_iv: number
  iv_skew: number
  iv_percentile?: number | null
  skew_curve: IVSkewItem[]
  is_simulated: boolean
  label: string
}

export interface ExpiryOverviewItem {
  expiry: string
  days_to_expiry: number
  total_call_oi: number
  total_put_oi: number
  pcr_oi?: number | null
  max_pain: number
  atm_iv: number
}

export interface ExpiryAnalysisResponse {
  underlying_key: string
  underlying_symbol: string
  underlying_price: number
  calendar_convention: string
  expiries: ExpiryOverviewItem[]
  is_simulated: boolean
  label: string
}
