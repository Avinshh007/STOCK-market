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
