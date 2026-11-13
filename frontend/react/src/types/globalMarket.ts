/**
 * Type definitions for Global Market Context & Institutional Flows (FII/DII).
 * Strictly mirrors backend schemas in backend/app/schemas/global_market.py
 */

export interface GlobalMarketSummaryItem {
  symbol: string
  display_name: string
  category: string
  price?: number | null
  change?: number | null
  change_pct?: number | null
  freshness: 'FRESH' | 'STALE' | 'DELAYED' | string
  data_source: string
  is_simulated: boolean
  status_label: 'OPERATIONAL' | 'LICENSE_REQUIRED' | 'STALE' | string
  market_timestamp?: string | null
}

export interface GlobalMarketSummaryResponse {
  us_indices: GlobalMarketSummaryItem[]
  commodities: GlobalMarketSummaryItem[]
  currencies: GlobalMarketSummaryItem[]
  volatility: GlobalMarketSummaryItem[]
  gift_nifty?: GlobalMarketSummaryItem | null
  generated_at: string
  disclaimer: string
}

export interface GlobalCueResponse {
  risk_environment: 'RISK_ON' | 'RISK_OFF' | 'MIXED' | string
  external_bias: 'POSITIVE' | 'NEGATIVE' | 'MIXED' | 'INSUFFICIENT_DATA' | string
  confidence_score: number
  supporting_observations: string[]
  conflicting_observations: string[]
  stale_warnings: string[]
  asset_biases: Record<string, string>
  is_simulated: boolean
  disclaimer: string
  timestamp: string
}

export interface InstitutionalFlowItem {
  id: number
  trading_date: string
  fii_buy_value: number
  fii_sell_value: number
  fii_net_value: number
  dii_buy_value: number
  dii_sell_value: number
  dii_net_value: number
  combined_net_value: number
  market_segment: string
  publication_timestamp: string
  retrieval_timestamp: string
  source_name: string
  is_simulated: boolean
  notes?: string | null
}

export interface FlowSummaryResponse {
  latest_trading_date?: string | null
  latest_fii_net: number
  latest_dii_net: number
  latest_combined_net: number
  cum_5d_fii_net: number
  cum_5d_dii_net: number
  cum_5d_combined_net: number
  cum_10d_fii_net: number
  cum_10d_dii_net: number
  cum_10d_combined_net: number
  cum_20d_fii_net: number
  cum_20d_dii_net: number
  cum_20d_combined_net: number
  fii_trend: string
  dii_trend: string
  flow_divergence: string
  market_segment: string
  is_simulated: boolean
  disclaimer: string
  timestamp: string
}

export interface FlowsListResponse {
  total_records: number
  page: number
  page_size: number
  flows: InstitutionalFlowItem[]
  timestamp: string
}

export interface GlobalSystemStatusResponse {
  module_10_status: string
  module_11_status: string
  total_instruments: number
  active_providers_count: number
  last_sync_timestamp?: string | null
  freshness_verdict: string
  gift_nifty_licensed: boolean
  gift_nifty_status: string
  timestamp: string
}

export interface GlobalSyncResponse {
  status: string
  providers_synced: number
  instruments_updated: number
  flows_updated: number
  errors: string[]
  timestamp: string
}
