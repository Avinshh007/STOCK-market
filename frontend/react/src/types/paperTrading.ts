/**
 * Type definitions for Paper Trading Execution, Strategy Management & Journal (Modules 11 & 18).
 * Mirrors backend/app/schemas/paper_trading.py and operations.py
 */

export interface StrategyItem {
  id: number
  strategy_id: string
  name: string
  description?: string | null
  applicable_instruments: string[]
  timeframe: string
  market_segment: string
  is_active: boolean
  is_archived: boolean
  active_version: number
  parameters: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface StrategySignalItem {
  id: number
  signal_id: string
  strategy_id: string
  version_number: number
  symbol: string
  timeframe: string
  direction: 'BUY' | 'SELL' | string
  signal_timestamp: string
  reference_price: number
  suggested_entry_price: number
  stop_loss_price: number
  target_price: number
  reward_to_risk_ratio: number
  conditions_satisfied: string[]
  conditions_unmet: string[]
  supporting_evidence: Record<string, unknown>
  invalidation_conditions: string[]
  conviction_score: number
  status: 'PENDING' | 'EXECUTED' | 'INVALIDATED' | 'EXPIRED' | string
  is_simulated: boolean
  created_at: string
}

export interface SimulatedOrderItem {
  id: number
  order_id: string
  client_order_id?: string | null
  strategy_id?: string | null
  signal_id?: string | null
  symbol: string
  market_segment: string
  order_type: 'MARKET' | 'LIMIT' | 'STOP_MARKET' | 'STOP_LIMIT' | string
  direction: 'BUY' | 'SELL' | string
  price?: number | null
  trigger_price?: number | null
  quantity: number
  lot_size: number
  status: 'SUBMITTED' | 'PENDING' | 'FILLED' | 'PARTIALLY_FILLED' | 'CANCELLED' | 'REJECTED' | 'EXPIRED' | string
  filled_quantity: number
  remaining_quantity: number
  average_fill_price?: number | null
  slippage_incurred: number
  costs_incurred: number
  rejection_reason?: string | null
  is_simulated: boolean
  data_provenance: string
  submitted_at: string
  filled_at?: string | null
  cancelled_at?: string | null
  expired_at?: string | null
  created_at: string
  updated_at: string
}

export interface SimulatedPositionItem {
  id: number
  position_id: string
  strategy_id?: string | null
  symbol: string
  market_segment: string
  direction: 'BUY' | 'SELL' | string
  quantity: number
  lot_size: number
  average_entry_price: number
  current_market_price: number
  stop_loss_price: number
  target_price: number
  trailing_stop_enabled: boolean
  trailing_stop_distance: number
  trailing_stop_price?: number | null
  highest_price_seen?: number | null
  lowest_price_seen?: number | null
  unrealized_pnl: number
  realized_pnl: number
  total_costs: number
  status: 'OPEN' | 'CLOSED' | string
  is_simulated: boolean
  opened_at: string
  closed_at?: string | null
}

export interface SimulatedTradeItem {
  id: number
  trade_id: string
  position_id: string
  strategy_id?: string | null
  symbol: string
  direction: string
  quantity: number
  entry_price: number
  exit_price: number
  entry_time: string
  exit_time: string
  duration_seconds: number
  gross_pnl: number
  total_costs: number
  net_pnl: number
  return_pct: number
  exit_reason: string
  cost_model_version: string
}

export interface PortfolioSnapshotResponse {
  id?: number | null
  snapshot_id: string
  session_date: string
  total_capital: number
  available_margin: number
  allocated_margin: number
  unrealized_pnl: number
  realized_pnl: number
  daily_loss_pct: number
  drawdown_pct: number
  open_positions_count: number
  open_orders_count: number
  total_trades_today: number
  is_simulated: boolean
  timestamp: string
}

export interface StrategyPerformanceResponse {
  strategy_id: string
  as_of_date: string
  total_trades: number
  winning_trades: number
  losing_trades: number
  scratch_trades: number
  win_rate: number
  profit_factor: number
  expectancy: number
  gross_profit: number
  gross_loss: number
  net_pnl: number
  total_costs: number
  max_drawdown: number
  max_drawdown_pct: number
  sharpe_ratio: number
  sortino_ratio: number
  avg_trade_pnl: number
}

export interface TradingJournalEntryItem {
  id: number
  entry_id: string
  session_date: string
  symbol: string
  direction: string
  status: 'OPEN' | 'CLOSED' | string
  is_hypothetical: boolean
  provenance: string
  proposed_entry_price: number
  executed_entry_price?: number | null
  stop_loss_price: number
  target_price: number
  exit_price?: number | null
  quantity: number
  lot_size: number
  entry_time: string
  exit_time?: string | null
  exit_reason?: string | null
  realized_pnl?: number | null
  return_pct?: number | null
  risk_assessment_id?: string | null
  bias_snapshot_id?: string | null
  bias_score_at_entry?: number | null
  bias_classification_at_entry?: string | null
  technical_setup_notes?: string | null
  lessons_learned?: string | null
  tags?: string[]
  created_at: string
  updated_at: string
}

export interface TradingJournalSummaryResponse {
  total_trades: number
  open_positions: number
  closed_trades: number
  winning_trades: number
  losing_trades: number
  win_rate_pct: number
  total_realized_pnl: number
  profit_factor: number
  average_return_pct: number
  best_trade_pnl: number
  worst_trade_pnl: number
  disclaimer: string
}

export interface OptionsExposureResponse {
  max_allowed_exposure: number
  total_committed_exposure: number
  positions_exposure: number
  orders_reserved_exposure: number
  available_exposure: number
  open_options_positions_count: number
  pending_options_orders_count: number
}

export interface OptionContractSelectionResponse {
  decision: string
  status: string
  selected_contract?: string | null
  underlying_symbol: string
  target_option_type?: string | null
  bias_classification: string
  combined_score: number
  strike?: number | null
  expiry?: string | null
  delta?: number | null
  ltp?: number | null
  lot_size?: number | null
  tick_size?: number | null
  premium_source: string
  data_provenance: string
  is_synthetic?: boolean
  instrument_master_verified?: boolean
  price_source?: string
  quote_freshness?: string
  quote_age_seconds?: number | null
  data_source_provenance?: string
  exchange_provenance?: string
  expiry_validation_status?: string
  is_live_price?: boolean
  liquidity_checks: Record<string, unknown>
  selection_rationale: string
  rejection_reasons: string[]
}

export interface IntradayStrategyConfig {
  strategy_id: string
  strategy_name: string
  premium_exposure_cap: number
  planned_per_trade_loss: number
  normal_profit_target: number
  normal_profit_target_min: number
  normal_profit_target_max: number
  exceptional_profit_cap: number
  trailing_stop_enabled: boolean
  trailing_stop_distance_points: number
  entry_cutoff_ist: string
  exit_cutoff_ist: string
  target_delta_min: number
  target_delta_max: number
  is_active: boolean
}

export interface IntradayOptionTradeItem {
  position_id: string
  symbol: string
  option_type: string
  direction: string
  quantity: number
  lot_size: number
  entry_price: number
  current_market_price: number
  highest_price_seen: number
  lowest_price_seen: number
  gross_pnl: number
  total_costs: number
  net_pnl: number
  stop_loss_price?: number | null
  trailing_stop_price?: number | null
  trade_mode: string
  status: string
  entry_time?: string | null
  safety_status: string
  data_provenance: string
}

export interface IntradayTradeEvaluationResponse {
  positions_evaluated: number
  positions_exited: number
  trades_evaluated: Array<Record<string, unknown>>
}

export interface OptionsMonitorStatus {
  status: 'RUNNING' | 'STANDBY' | 'DEGRADED' | 'STOPPED'
  is_leader: boolean
  worker_id: string
  monitoring_interval_seconds: number
  price_refresh_cadence_seconds: number
  session_status: string
  data_freshness_status: 'FRESH' | 'STALE' | 'FEED_UNAVAILABLE'
  data_provenance: string
  exit_protection_status: 'AUTOMATIC_EXIT_PROTECTION_AVAILABLE' | 'AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE'
  stale_threshold_seconds: number
  underlying_freshness_status: string
  option_freshness_status: string
  affected_positions: string[]
  open_positions_monitored: number
  positions_exited_total: number
  last_evaluation_timestamp: string | null
  next_evaluation_timestamp: string | null
  last_price_update_timestamp: string | null
  active_rules: {
    planned_per_trade_loss: number
    normal_profit_target: number
    exceptional_profit_cap: number
    trailing_stop_enabled: boolean
    trailing_stop_distance_points: number
    entry_cutoff_ist: string
    exit_cutoff_ist: string
    failsafe_eod_cutoff_ist: string
    stale_threshold_seconds?: number
  }
  latest_trigger?: {
    position_id: string
    symbol: string
    action: string
    exit_reason: string
    net_pnl: number
  } | null
  stale_feed_warning?: string | null
  last_error?: string | null
  positions_detail: Array<{
    position_id: string
    symbol: string
    quantity: number
    entry_price: number
    current_price: number
    last_valid_price?: number
    last_valid_timestamp?: string | null
    is_executable_price?: boolean
    is_stale?: boolean
    exit_protection_status?: string
    highest_price_seen: number
    trailing_stop_price?: number | null
    gross_pnl: number
    net_pnl: number
    mode: string
    safety_status: string
  }>
}

