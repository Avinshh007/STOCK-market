/**
 * Type definitions for Technical Analysis & Market Structure module.
 * Exactly matches backend schemas in backend/app/schemas/analytics.py
 */

export interface IndicatorPoint {
  timestamp: string
  close: number
  ema_9?: number | null
  ema_20?: number | null
  ema_50?: number | null
  ema_200?: number | null
  sma_20?: number | null
  sma_50?: number | null
  sma_200?: number | null
  rsi_14?: number | null
  macd?: number | null
  macd_signal?: number | null
  macd_hist?: number | null
  roc_14?: number | null
  atr_14?: number | null
  bb_upper?: number | null
  bb_middle?: number | null
  bb_lower?: number | null
  bb_percent_b?: number | null
  bb_bandwidth?: number | null
  hv_20?: number | null
  vwap?: number | null
  volume_sma_20?: number | null
  rvol?: number | null
  supertrend?: number | null
  supertrend_direction?: number | null
}

export interface IndicatorsQueryResponse {
  instrument_key: string
  timeframe: string
  candles_count: number
  is_simulated: boolean
  label: string
  latest_indicators: IndicatorPoint
  series: IndicatorPoint[]
}

export interface PivotsData {
  instrument_key: string
  timeframe: string
  is_simulated: boolean
  pdh?: number | null
  pdl?: number | null
  pdc?: number | null
  pivot?: number | null
  r1?: number | null
  s1?: number | null
  r2?: number | null
  s2?: number | null
  r3?: number | null
  s3?: number | null
  fib_r1?: number | null
  fib_s1?: number | null
  fib_r2?: number | null
  fib_s2?: number | null
  fib_r3?: number | null
  fib_s3?: number | null
}

export interface SupportResistanceZone {
  level_type: 'SUPPORT' | 'RESISTANCE' | string
  price: number
  touch_count: number
  first_touch: string
  last_touch: string
  strength: number
}

export interface SwingPoint {
  price: number
  timestamp: string
  confirmed_at: string
  type: 'SWING_HIGH' | 'SWING_LOW' | string
}

export interface SupportResistanceResponse {
  instrument_key: string
  timeframe: string
  is_simulated: boolean
  supports: SupportResistanceZone[]
  resistances: SupportResistanceZone[]
  recent_swings: SwingPoint[]
}

export interface CandlePatternItem {
  pattern_name: string
  direction: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | string
  timestamp: string
  confirmed_at: string
  price: number
  confidence: number
  details: string
}

export interface CandlePatternsResponse {
  instrument_key: string
  timeframe: string
  is_simulated: boolean
  total_patterns: number
  patterns: CandlePatternItem[]
}

export interface TrendClassification {
  instrument_key: string
  timeframe: string
  is_simulated: boolean
  trend: 'BULLISH' | 'BEARISH' | 'SIDEWAYS' | string
  conviction: number
  score: number
  reasons: string[]
  current_price?: number | null
  ema_20?: number | null
  ema_50?: number | null
  rsi_14?: number | null
}

export interface MarketStructureOverview {
  instrument_key: string
  timeframe: string
  is_simulated: boolean
  label: string
  previous_day: {
    pdh?: number | null
    pdl?: number | null
    pdo?: number | null
    pdc?: number | null
  }
  previous_week: {
    pwh?: number | null
    pwl?: number | null
    pwc?: number | null
  }
  opening_range: {
    high?: number | null
    low?: number | null
    range?: number | null
    status?: string | null
    breakout?: string | null
  }
  gap: {
    type?: string | null
    points?: number | null
    pct?: number | null
    status?: string | null
    filled?: boolean | null
  }
  trend: TrendClassification
  pivots: PivotsData
  key_supports: SupportResistanceZone[]
  key_resistances: SupportResistanceZone[]
  recent_patterns: CandlePatternItem[]
}
