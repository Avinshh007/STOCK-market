/**
 * Type definitions for Backtesting & Strategy Validation (Modules 13 & 14).
 * Mirrors backend/app/schemas/backtest.py
 */

export interface CostModelConfig {
  market_segment: string
  brokerage_flat: number
  brokerage_pct: number
  stt_rate?: number | null
  exchange_txn_rate?: number | null
  gst_rate: number
  stamp_duty_rate?: number | null
  sebi_turnover_rate: number
  slippage_bps: number
  spread_bps: number
  lot_size: number
  cost_model_label: string
}

export interface BacktestStrategyConfig {
  strategy_name: string
  strategy_type: string
  bias_entry_threshold: number
  bias_short_threshold: number
  min_conviction: number
  require_mtf_confirmation: boolean
  options_context_filter: boolean
  stop_loss_pct: number
  take_profit_pct: number
  use_trailing_stop: boolean
  trailing_stop_pct: number
  max_holding_bars: number
  session_close_exit: boolean
}

export interface BacktestRunRequest {
  symbol: string
  timeframe: string
  initial_capital: number
  position_size_pct: number
  strategy_config?: Partial<BacktestStrategyConfig>
  cost_config?: Partial<CostModelConfig>
  dataset_name?: string | null
}

export interface BacktestTradeItem {
  trade_number: number
  symbol: string
  direction: string // BUY or SELL
  entry_timestamp: string
  entry_price: number
  entry_slippage: number
  quantity: number
  entry_reason: string
  exit_timestamp: string
  exit_price: number
  exit_slippage: number
  exit_reason: string
  holding_duration_minutes: number
  gross_pnl: number
  total_transaction_costs: number
  net_pnl: number
  pnl_percentage: number
  is_winning_trade: boolean
  is_ambiguous_bar?: boolean
  is_gap_exit?: boolean
}

export interface BacktestMetricsSchema {
  total_trades: number
  winning_trades: number
  losing_trades: number
  breakeven_trades: number
  win_rate_pct: number
  gross_profit: number
  gross_loss: number
  net_profit: number
  profit_factor: number
  expectancy: number
  average_trade_pnl: number
  average_winning_trade: number
  average_losing_trade: number
  win_loss_ratio: number
  max_drawdown: number
  max_drawdown_pct: number
  average_drawdown_pct: number
  sharpe_ratio: number
  sortino_ratio: number
  calmar_ratio: number
  max_consecutive_wins: number
  max_consecutive_losses: number
  avg_holding_duration_minutes: number
  exposure_pct: number
  benchmark_symbol: string
  benchmark_return_pct: number
  alpha_pct: number
}

export interface EquityPointItem {
  timestamp: string
  equity: number
  drawdown_pct: number
  trade_number?: number | null
}

export interface BacktestRunResponse {
  run_id: string
  strategy_name: string
  symbol: string
  timeframe: string
  start_date: string
  end_date: string
  initial_capital: number
  final_equity: number
  net_profit: number
  gross_profit: number
  gross_loss: number
  total_costs: number
  return_pct: number
  status: string
  execution_time_seconds: number
  data_provenance: string
  is_simulated: boolean
  cost_model_version: string
  market_segment: string
  bias_config_version: string
  metrics: BacktestMetricsSchema
  trades_sample: BacktestTradeItem[]
  equity_curve: EquityPointItem[]
  provenance_disclaimer?: string
  created_at: string
}

export interface BacktestRunSummaryItem {
  id: number
  run_id: string
  strategy_name: string
  symbol: string
  timeframe: string
  start_date: string
  end_date: string
  initial_capital: number
  final_equity: number
  net_profit: number
  return_pct: number
  status: string
  execution_time_seconds: number
  data_provenance: string
  is_simulated: boolean
  cost_model_version: string
  market_segment: string
  created_at: string
}

export interface BacktestDatasetItem {
  id: number
  dataset_name: string
  instrument_key: string
  symbol: string
  timeframe: string
  start_timestamp: string
  end_timestamp: string
  total_candles: number
  has_gaps: boolean
  gap_count: number
  data_provenance: string
  is_simulated: boolean
  data_source: string
  notes?: string | null
  created_at: string
}

export interface BacktestStrategyRecord {
  id: number
  strategy_name: string
  strategy_type: string
  description?: string | null
  parameters_json: string
  is_active: boolean
  version: string
  created_at: string
}

export interface HorizonAccuracySummary {
  horizon: string
  unique_snapshots: number
  total_predictions: number
  evaluable_predictions: number
  insufficient_data_count: number
  directional_predictions: number
  correct_directional: number
  directional_accuracy_pct: number
  neutral_predictions: number
  neutral_contained: number
  neutral_accuracy_pct: number
  sample_verdict: string
}

export interface PredictionEvaluationItem {
  id?: number | null
  snapshot_id?: number | null
  symbol: string
  timeframe: string
  prediction_timestamp: string
  bias_score: number
  bias_classification: string
  conviction_score: number
  is_directional: boolean
  horizon: string
  target_timestamp: string
  reference_price: number
  actual_future_price?: number | null
  realized_change?: number | null
  realized_change_pct?: number | null
  accuracy_verdict: string
  market_regime?: string | null
  conviction_bucket: string
  has_sufficient_data: boolean
  data_provenance: string
  is_simulated: boolean
}

export interface PredictionEvaluationSummaryResponse {
  symbol: string
  unique_snapshots_evaluated: number
  total_evaluated: number
  evaluable_observations_count: number
  insufficient_data_count: number
  directional_sample_count: number
  overall_directional_accuracy_pct: number
  sample_verdict: string
  accuracy_by_horizon: HorizonAccuracySummary[]
  accuracy_by_regime: Record<string, number>
  accuracy_by_conviction: Record<string, number>
  evaluations: PredictionEvaluationItem[]
  data_provenance: string
  is_simulated: boolean
  label: string
  disclaimer: string
  timestamp: string
}

export interface WalkForwardWindowResult {
  window_index: number
  train_start: string
  train_end: string
  test_start: string
  test_end: string
  in_sample_return_pct: number
  in_sample_sharpe: number
  in_sample_win_rate_pct: number
  in_sample_trades: number
  out_of_sample_return_pct: number
  out_of_sample_sharpe: number
  out_of_sample_win_rate_pct: number
  out_of_sample_trades: number
  robustness_ratio?: number | null
}

export interface WalkForwardResponse {
  strategy_name: string
  symbol: string
  timeframe: string
  total_windows: number
  windows: WalkForwardWindowResult[]
  avg_in_sample_return_pct: number
  avg_out_of_sample_return_pct: number
  walk_forward_efficiency_ratio?: number | null
  is_overfitted: boolean
  overfitting_verdict: string
  verdict_explanation: string
  data_provenance: string
  is_simulated: boolean
  timestamp: string
}

export interface BacktestStatusResponse {
  module_13_status: string
  module_14_status: string
  total_available_datasets: number
  total_backtest_runs: number
  total_predictions_evaluated: number
  active_cost_model: string
  timestamp: string
}
