import React, { useState, useEffect, useCallback } from 'react'
import {
  History,
  Play,
  RotateCcw,
  ShieldAlert,
  AlertTriangle,
  Layers,
  BarChart2,
  Sliders,
  Award,
  RefreshCw,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import type {
  BacktestRunResponse,
  BacktestRunSummaryItem,
  BacktestDatasetItem,
  BacktestStrategyRecord,
  WalkForwardResponse,
  PredictionEvaluationSummaryResponse,
  BacktestStatusResponse,
  BacktestTradeItem,
  EquityPointItem,
} from '@/types/backtest'

type BacktestTab = 'performance' | 'walkForward' | 'predictions' | 'datasets'

const SUPPORTED_INDICES = ['NIFTY 50', 'BANK NIFTY', 'FINNIFTY']
const TIMEFRAMES = ['5m', '15m', '30m', '1h', '1d']

export const Backtesting: React.FC = () => {
  const [activeTab, setActiveTab] = useState<BacktestTab>('performance')

  // Configuration States
  const [selectedSymbol, setSelectedSymbol] = useState<string>('NIFTY 50')
  const [selectedTimeframe, setSelectedTimeframe] = useState<string>('15m')
  const [selectedStrategy, setSelectedStrategy] = useState<string>('MultiFactor_Bias_Continuation')
  const [initialCapital, setInitialCapital] = useState<number>(100000)
  const [positionSizePct, setPositionSizePct] = useState<number>(0.95)

  // Data States
  const [strategies, setStrategies] = useState<BacktestStrategyRecord[]>([])
  const [datasets, setDatasets] = useState<BacktestDatasetItem[]>([])
  const [runsList, setRunsList] = useState<BacktestRunSummaryItem[]>([])
  const [currentRun, setCurrentRun] = useState<BacktestRunResponse | null>(null)
  const [walkForwardData, setWalkForwardData] = useState<WalkForwardResponse | null>(null)
  const [predictionData, setPredictionData] = useState<PredictionEvaluationSummaryResponse | null>(null)
  const [statusTelemetry, setStatusTelemetry] = useState<BacktestStatusResponse | null>(null)

  // Operational States
  const [loading, setLoading] = useState<boolean>(true)
  const [runningBacktest, setRunningBacktest] = useState<boolean>(false)
  const [runningWalkForward, setRunningWalkForward] = useState<boolean>(false)
  const [runningPredictions, setRunningPredictions] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  // 1. Load Initial Catalog & Status
  const loadMetadata = useCallback(async () => {
    try {
      setError(null)
      const [stratResp, dataResp, runsResp, statusResp] = await Promise.all([
        apiClient.get<BacktestStrategyRecord[]>('/backtest/strategies'),
        apiClient.get<BacktestDatasetItem[]>('/backtest/datasets'),
        apiClient.get<BacktestRunSummaryItem[]>('/backtest/runs', { params: { limit: 20 } }),
        apiClient.get<BacktestStatusResponse>('/backtest/status'),
      ])

      setStrategies(stratResp.data)
      setDatasets(dataResp.data)
      setRunsList(runsResp.data)
      setStatusTelemetry(statusResp.data)

      // If there are runs, auto-load the latest one
      if (runsResp.data && runsResp.data.length > 0) {
        const latestRunId = runsResp.data[0].run_id
        const detailResp = await apiClient.get<BacktestRunResponse>(`/backtest/runs/${latestRunId}`)
        setCurrentRun(detailResp.data)
      }
    } catch (err) {
      console.error('Failed to load backtest metadata:', err)
      setError('Failed to load backtest catalogs and previous runs.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadMetadata()
  }, [loadMetadata])

  // 2. Select Run from History
  const handleSelectRun = async (runId: string) => {
    try {
      setLoading(true)
      const resp = await apiClient.get<BacktestRunResponse>(`/backtest/runs/${runId}`)
      setCurrentRun(resp.data)
      setSelectedSymbol(resp.data.symbol)
      setSelectedTimeframe(resp.data.timeframe)
      setSelectedStrategy(resp.data.strategy_name)
    } catch (err) {
      console.error('Failed to fetch run details:', err)
      setError('Failed to fetch run details.')
    } finally {
      setLoading(false)
    }
  }

  // 3. Trigger New Backtest Run
  const handleExecuteBacktest = async () => {
    try {
      setRunningBacktest(true)
      setError(null)

      const payload = {
        symbol: selectedSymbol,
        timeframe: selectedTimeframe,
        initial_capital: initialCapital,
        position_size_pct: positionSizePct,
        strategy_config: {
          strategy_name: selectedStrategy,
          strategy_type: 'BIAS_THRESHOLD',
          bias_entry_threshold: 25.0,
          bias_short_threshold: -25.0,
          min_conviction: 0.6,
          require_mtf_confirmation: true,
          options_context_filter: true,
          stop_loss_pct: 0.008,
          take_profit_pct: 0.016,
          use_trailing_stop: false,
          trailing_stop_pct: 0.005,
          max_holding_bars: 30,
          session_close_exit: true,
        },
      }

      const resp = await apiClient.post<BacktestRunResponse>('/backtest/run', payload)
      setCurrentRun(resp.data)

      // Refresh runs list
      const runsResp = await apiClient.get<BacktestRunSummaryItem[]>('/backtest/runs', { params: { limit: 20 } })
      setRunsList(runsResp.data)
      if (statusTelemetry) {
        setStatusTelemetry({ ...statusTelemetry, total_backtest_runs: statusTelemetry.total_backtest_runs + 1 })
      }
    } catch (err: unknown) {
      console.error('Backtest execution failed:', err)
      setError('Backtest execution failed. Ensure historical candles exist for the chosen symbol/timeframe.')
    } finally {
      setRunningBacktest(false)
    }
  }

  // 4. Trigger Walk-Forward Analysis
  const handleRunWalkForward = async () => {
    try {
      setRunningWalkForward(true)
      setError(null)
      const payload = {
        symbol: selectedSymbol,
        timeframe: selectedTimeframe,
        initial_capital: initialCapital,
        position_size_pct: positionSizePct,
      }
      const resp = await apiClient.post<WalkForwardResponse>('/backtest/walk-forward', payload, {
        params: { num_windows: 3 },
      })
      setWalkForwardData(resp.data)
    } catch (err) {
      console.error('Walk-forward analysis failed:', err)
      setError('Walk-forward analysis failed.')
    } finally {
      setRunningWalkForward(false)
    }
  }

  // 5. Trigger Historical Prediction Evaluation
  const handleRunPredictions = async () => {
    try {
      setRunningPredictions(true)
      setError(null)
      const resp = await apiClient.post<PredictionEvaluationSummaryResponse>('/backtest/evaluate-predictions', null, {
        params: { symbol: selectedSymbol },
      })
      setPredictionData(resp.data)
    } catch (err) {
      console.error('Prediction evaluation failed:', err)
      setError('Prediction evaluation failed.')
    } finally {
      setRunningPredictions(false)
    }
  }

  // Number formatting
  const formatNum = (val: number | null | undefined, decimals: number = 2) => {
    if (val === null || val === undefined || isNaN(val)) return '—'
    return val.toLocaleString('en-IN', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  }

  // Equity Curve SVG path generator
  const renderEquitySvg = (points: EquityPointItem[]) => {
    if (!points || points.length < 2) {
      return (
        <div className="h-44 flex items-center justify-center text-xs text-muted-foreground font-mono">
          Insufficient data points to construct equity curve.
        </div>
      )
    }

    const width = 800
    const height = 180
    const padding = 20

    const equities = points.map((p) => p.equity)
    const minEq = Math.min(...equities) * 0.995
    const maxEq = Math.max(...equities) * 1.005
    const range = maxEq - minEq || 1

    const getX = (idx: number) => padding + (idx / (points.length - 1)) * (width - 2 * padding)
    const getY = (val: number) => height - padding - ((val - minEq) / range) * (height - 2 * padding)

    const pathData = points
      .map((p, idx) => `${idx === 0 ? 'M' : 'L'} ${getX(idx).toFixed(1)} ${getY(p.equity).toFixed(1)}`)
      .join(' ')

    const areaData = `${pathData} L ${getX(points.length - 1).toFixed(1)} ${height - padding} L ${getX(0).toFixed(1)} ${
      height - padding
    } Z`

    const isProfit = points[points.length - 1].equity >= points[0].equity

    return (
      <div className="relative w-full overflow-hidden">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-44 overflow-visible">
          <defs>
            <linearGradient id="eqGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={isProfit ? '#10b981' : '#f43f5e'} stopOpacity="0.3" />
              <stop offset="100%" stopColor={isProfit ? '#10b981' : '#f43f5e'} stopOpacity="0.0" />
            </linearGradient>
          </defs>

          {/* Area fill */}
          <path d={areaData} fill="url(#eqGradient)" />

          {/* Line stroke */}
          <path
            d={pathData}
            fill="none"
            stroke={isProfit ? '#10b981' : '#f43f5e'}
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {/* Points */}
          {points.map((p, idx) => (
            <circle
              key={idx}
              cx={getX(idx)}
              cy={getY(p.equity)}
              r="3.5"
              className={isProfit ? 'fill-emerald-400' : 'fill-rose-400'}
            />
          ))}
        </svg>

        <div className="flex justify-between items-center text-[10px] text-muted-foreground font-mono mt-1 px-2 border-t border-border/30 pt-1">
          <span>Start: ₹{formatNum(points[0].equity, 0)}</span>
          <span className={isProfit ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
            Peak: ₹{formatNum(Math.max(...equities), 0)}
          </span>
          <span>Final: ₹{formatNum(points[points.length - 1].equity, 0)}</span>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* 1. Header & Telemetry */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border/40 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-500/10 rounded-lg text-blue-400 border border-blue-500/20">
              <History className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  Strategy Backtesting & Validation Engine
                </h1>
                <Badge variant="outline" className="border-blue-500/40 text-blue-400 text-xs">
                  Modules 13 & 14
                </Badge>
                <Badge variant="warning" className="text-xs">
                  {currentRun?.data_provenance || 'SIMULATED'}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                Event-driven simulation, realistic Indian transaction cost modeling (ESTIMATED_NSE_v2), and out-of-sample walk-forward validation
              </p>
            </div>
          </div>
        </div>

        {/* Status Telemetry Pills & Refresh */}
        <div className="flex items-center gap-2.5">
          {statusTelemetry && (
            <div className="flex items-center gap-2 text-xs font-mono text-muted-foreground">
              <div className="flex items-center gap-1.5 bg-card border border-border px-2.5 py-1 rounded">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                <span>Status: <strong className="text-foreground">{statusTelemetry.module_13_status}</strong></span>
              </div>
              <div className="bg-card border border-border px-2.5 py-1 rounded">
                <span>Runs: <strong className="text-foreground">{statusTelemetry.total_backtest_runs}</strong></span>
              </div>
              <div className="bg-card border border-border px-2.5 py-1 rounded">
                <span>Datasets: <strong className="text-foreground">{statusTelemetry.total_available_datasets}</strong></span>
              </div>
            </div>
          )}

          <Button
            variant="outline"
            size="sm"
            onClick={loadMetadata}
            disabled={loading}
            className="text-xs h-8 gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Mandatory Regulatory / Heuristic Backtest Disclaimer */}
      <div className="bg-amber-950/20 border border-amber-500/30 rounded-lg p-3 text-xs text-amber-200/90 flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div className="leading-relaxed">
          <span className="font-semibold text-amber-300">NOTICE: </span>
          Backtest results reflect simulated execution with modeled Indian transaction costs (Brokerage ₹20, STT, GST 18%, Stamp Duty, SEBI turnover, and slippage). Simulated or synthetic backtests do not guarantee future profitability or represent actual broker fills.
        </div>
      </div>

      {/* Error state alert */}
      {error && (
        <div className="bg-rose-950/30 border border-rose-500/40 rounded-lg p-3 text-xs text-rose-300 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-rose-400" />
            <span>{error}</span>
          </div>
          <Button variant="outline" size="sm" onClick={loadMetadata} className="h-6 text-[10px]">
            Dismiss
          </Button>
        </div>
      )}

      {/* 2. Backtest Configurator Card */}
      <Card className="p-4 bg-card/60 border-border/70 space-y-4">
        <div className="flex items-center justify-between border-b border-border/40 pb-2.5">
          <span className="text-xs font-bold text-foreground uppercase tracking-wider flex items-center gap-1.5">
            <Sliders className="w-4 h-4 text-primary" />
            Backtest Execution Parameters
          </span>

          {/* Historical Run Selector Dropdown */}
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">Select Previous Run:</span>
            <select
              value={currentRun?.run_id || ''}
              onChange={(e) => handleSelectRun(e.target.value)}
              className="text-xs bg-muted/40 border border-border rounded px-2.5 py-1 text-foreground font-mono focus:outline-none focus:border-primary"
            >
              {runsList.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {r.strategy_name} | {r.symbol} ({r.timeframe}) — {r.return_pct > 0 ? `+${r.return_pct}%` : `${r.return_pct}%`}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-6 gap-3 items-end">
          {/* Strategy Template */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold text-muted-foreground block">Strategy Template</label>
            <select
              value={selectedStrategy}
              onChange={(e) => setSelectedStrategy(e.target.value)}
              className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-medium focus:outline-none focus:border-primary"
            >
              {strategies.map((s) => (
                <option key={s.id} value={s.strategy_name}>
                  {s.strategy_name}
                </option>
              ))}
              {strategies.length === 0 && (
                <option value="MultiFactor_Bias_Continuation">MultiFactor_Bias_Continuation</option>
              )}
            </select>
          </div>

          {/* Target Symbol */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold text-muted-foreground block">Target Index / Symbol</label>
            <select
              value={selectedSymbol}
              onChange={(e) => setSelectedSymbol(e.target.value)}
              className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-medium focus:outline-none focus:border-primary"
            >
              {SUPPORTED_INDICES.map((sym) => (
                <option key={sym} value={sym}>
                  {sym}
                </option>
              ))}
            </select>
          </div>

          {/* Timeframe */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold text-muted-foreground block">Candle Timeframe</label>
            <select
              value={selectedTimeframe}
              onChange={(e) => setSelectedTimeframe(e.target.value)}
              className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-medium focus:outline-none focus:border-primary"
            >
              {TIMEFRAMES.map((tf) => (
                <option key={tf} value={tf}>
                  {tf}
                </option>
              ))}
            </select>
          </div>

          {/* Starting Capital */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold text-muted-foreground block">Starting Capital (₹)</label>
            <input
              type="number"
              value={initialCapital}
              onChange={(e) => setInitialCapital(Number(e.target.value))}
              step={10000}
              className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-mono focus:outline-none focus:border-primary"
            />
          </div>

          {/* Allocation % */}
          <div className="space-y-1.5">
            <label className="text-[11px] font-semibold text-muted-foreground block">Allocation (%)</label>
            <input
              type="number"
              value={Math.round(positionSizePct * 100)}
              onChange={(e) => setPositionSizePct(Math.min(100, Math.max(1, Number(e.target.value))) / 100)}
              step={5}
              min={5}
              max={100}
              className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-mono focus:outline-none focus:border-primary"
            />
          </div>

          {/* Run Backtest Button */}
          <div>
            <Button
              onClick={handleExecuteBacktest}
              disabled={runningBacktest}
              className="w-full text-xs h-8 gap-1.5 bg-blue-600 hover:bg-blue-500 text-white font-semibold shadow-sm"
            >
              <Play className={`w-3.5 h-3.5 fill-current ${runningBacktest ? 'animate-spin' : ''}`} />
              {runningBacktest ? 'Simulating...' : 'Run Backtest'}
            </Button>
          </div>
        </div>

        {/* Cost Model Parameters Footnote */}
        <div className="pt-2 border-t border-border/30 flex flex-wrap items-center justify-between text-[11px] text-muted-foreground font-mono">
          <span>Cost Model: <strong>ESTIMATED_NSE_v2</strong> (Brokerage: ₹20/order | Slippage: 2.0 bps | Spread: 1.5 bps | GST: 18%)</span>
          <span className="text-emerald-400">Chronological Anti-Lookahead Execution @ bar t+1 Open</span>
        </div>
      </Card>

      {/* 3. Hero Performance Summary Strip (Active Run) */}
      {currentRun && (
        <Card className="p-5 bg-card/60 backdrop-blur border-border/70">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 border-b border-border/40 pb-3 mb-4">
            <div className="flex items-center gap-2">
              <span className="font-bold text-sm text-foreground">{currentRun.strategy_name}</span>
              <Badge variant="outline" className="text-xs font-mono">
                {currentRun.symbol} • {currentRun.timeframe}
              </Badge>
              <Badge variant="warning" className="text-[10px] font-mono">
                {currentRun.cost_model_version}
              </Badge>
            </div>
            <div className="text-xs text-muted-foreground font-mono flex items-center gap-2">
              <span>Run ID: <strong className="text-foreground">{currentRun.run_id}</strong></span>
              <span>•</span>
              <span>Exec: {currentRun.execution_time_seconds}s</span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-4 text-center">
            {/* Final Equity */}
            <div className="p-2.5 rounded-lg bg-muted/15 border border-border/40">
              <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Final Equity</span>
              <span className="text-lg font-bold font-mono text-foreground">
                ₹{formatNum(currentRun.final_equity, 2)}
              </span>
              <span className="text-[10px] text-muted-foreground block font-mono">
                Init: ₹{formatNum(currentRun.initial_capital, 0)}
              </span>
            </div>

            {/* Net Return % */}
            <div className="p-2.5 rounded-lg bg-muted/15 border border-border/40">
              <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Net Return</span>
              <span
                className={`text-lg font-bold font-mono ${
                  currentRun.return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                }`}
              >
                {currentRun.return_pct >= 0 ? `+${formatNum(currentRun.return_pct, 2)}%` : `${formatNum(currentRun.return_pct, 2)}%`}
              </span>
              <span className="text-[10px] text-muted-foreground block font-mono">
                P&L: ₹{formatNum(currentRun.net_profit, 2)}
              </span>
            </div>

            {/* Win Rate */}
            <div className="p-2.5 rounded-lg bg-muted/15 border border-border/40">
              <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Win Rate</span>
              <span className="text-lg font-bold font-mono text-emerald-400">
                {formatNum(currentRun.metrics?.win_rate_pct, 1)}%
              </span>
              <span className="text-[10px] text-muted-foreground block font-mono">
                {currentRun.metrics?.winning_trades}W / {currentRun.metrics?.losing_trades}L
              </span>
            </div>

            {/* Profit Factor */}
            <div className="p-2.5 rounded-lg bg-muted/15 border border-border/40">
              <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Profit Factor</span>
              <span className="text-lg font-bold font-mono text-primary">
                {formatNum(currentRun.metrics?.profit_factor, 2)}
              </span>
              <span className="text-[10px] text-muted-foreground block font-mono">
                Exp: ₹{formatNum(currentRun.metrics?.expectancy, 0)}
              </span>
            </div>

            {/* Max Drawdown */}
            <div className="p-2.5 rounded-lg bg-muted/15 border border-border/40">
              <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Max Drawdown</span>
              <span className="text-lg font-bold font-mono text-rose-400">
                {formatNum(currentRun.metrics?.max_drawdown_pct, 2)}%
              </span>
              <span className="text-[10px] text-muted-foreground block font-mono">
                ₹{formatNum(currentRun.metrics?.max_drawdown, 0)}
              </span>
            </div>

            {/* Total Transaction Costs */}
            <div className="p-2.5 rounded-lg bg-muted/15 border border-border/40">
              <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Modeled Costs</span>
              <span className="text-lg font-bold font-mono text-amber-400">
                ₹{formatNum(currentRun.total_costs, 2)}
              </span>
              <span className="text-[10px] text-muted-foreground block font-mono">
                Brokerage + STT + GST
              </span>
            </div>
          </div>
        </Card>
      )}

      {/* 4. Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-border/50 pb-2">
        <button
          onClick={() => setActiveTab('performance')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'performance'
              ? 'bg-blue-600/10 text-blue-400 border border-blue-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <BarChart2 className="w-3.5 h-3.5" />
          Equity Curve & Trade Logs ({currentRun?.trades_sample?.length || 0})
        </button>

        <button
          onClick={() => setActiveTab('walkForward')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'walkForward'
              ? 'bg-blue-600/10 text-blue-400 border border-blue-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Walk-Forward Validation (IS vs OOS)
        </button>

        <button
          onClick={() => setActiveTab('predictions')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'predictions'
              ? 'bg-blue-600/10 text-blue-400 border border-blue-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Award className="w-3.5 h-3.5" />
          Historical Prediction Evaluation Audit
        </button>

        <button
          onClick={() => setActiveTab('datasets')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'datasets'
              ? 'bg-blue-600/10 text-blue-400 border border-blue-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Layers className="w-3.5 h-3.5" />
          Datasets Catalog & Provenance ({datasets.length})
        </button>
      </div>

      {/* TAB 1: EQUITY CURVE & TRADE LOGS */}
      {activeTab === 'performance' && currentRun && (
        <div className="space-y-4">
          {/* Equity Curve Card */}
          <Card className="p-4 bg-card/60 border-border/70 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-foreground">Modeled Portfolio Equity Progression</h3>
                <p className="text-xs text-muted-foreground">
                  Simulated cash equity curve incorporating statutory Indian transaction taxes and slippage
                </p>
              </div>
              <Badge variant="neutral" className="text-xs font-mono">
                {currentRun.equity_curve?.length || 0} Data Points
              </Badge>
            </div>

            {renderEquitySvg(currentRun.equity_curve || [])}
          </Card>

          {/* Trade History Log Table */}
          <Card className="p-4 bg-card/60 border-border/70 space-y-3">
            <div className="flex items-center justify-between border-b border-border/40 pb-2">
              <h3 className="text-sm font-bold text-foreground">Executed Simulated Trade Records</h3>
              <span className="text-xs text-muted-foreground font-mono">
                Total Trades: {currentRun.trades_sample?.length || 0}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/30 border-b border-border/50 text-muted-foreground font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">#</th>
                    <th className="py-2.5 px-3">Direction</th>
                    <th className="py-2.5 px-3">Entry Time</th>
                    <th className="py-2.5 px-3">Entry Price</th>
                    <th className="py-2.5 px-3">Exit Time</th>
                    <th className="py-2.5 px-3">Exit Price</th>
                    <th className="py-2.5 px-3">Exit Reason</th>
                    <th className="py-2.5 px-3 text-right">Costs (₹)</th>
                    <th className="py-2.5 px-3 text-right">Gross P&L</th>
                    <th className="py-2.5 px-3 text-right">Net P&L (₹)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40 text-foreground font-mono">
                  {currentRun.trades_sample?.map((trade: BacktestTradeItem) => (
                    <tr key={trade.trade_number} className="hover:bg-muted/20 transition-colors">
                      <td className="py-2.5 px-3 font-bold">{trade.trade_number}</td>
                      <td className="py-2.5 px-3">
                        <Badge
                          variant={trade.direction === 'BUY' ? 'success' : 'destructive'}
                          className="text-[10px] py-0 px-1.5"
                        >
                          {trade.direction}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground">
                        {new Date(trade.entry_timestamp).toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 font-semibold">₹{formatNum(trade.entry_price, 2)}</td>
                      <td className="py-2.5 px-3 text-muted-foreground">
                        {new Date(trade.exit_timestamp).toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 font-semibold">₹{formatNum(trade.exit_price, 2)}</td>
                      <td className="py-2.5 px-3">
                        <Badge variant="outline" className="text-[10px] py-0 px-1">
                          {trade.exit_reason}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-right text-amber-400">
                        ₹{formatNum(trade.total_transaction_costs, 2)}
                      </td>
                      <td
                        className={`py-2.5 px-3 text-right ${
                          trade.gross_pnl > 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        ₹{formatNum(trade.gross_pnl, 2)}
                      </td>
                      <td
                        className={`py-2.5 px-3 text-right font-bold ${
                          trade.net_pnl > 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {trade.net_pnl > 0 ? `+₹${formatNum(trade.net_pnl, 2)}` : `₹${formatNum(trade.net_pnl, 2)}`}
                      </td>
                    </tr>
                  ))}

                  {(!currentRun.trades_sample || currentRun.trades_sample.length === 0) && (
                    <tr>
                      <td colSpan={10} className="py-8 text-center text-muted-foreground">
                        No trade signals generated under current parameters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* TAB 2: WALK-FORWARD VALIDATION */}
      {activeTab === 'walkForward' && (
        <div className="space-y-4">
          <Card className="p-4 bg-card/60 border-border/70 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border/40 pb-3">
              <div>
                <h3 className="text-sm font-bold text-foreground">Out-of-Sample Walk-Forward Validation</h3>
                <p className="text-xs text-muted-foreground">
                  Rolling chronological window evaluation to detect curve-fitting and measure Walk-Forward Efficiency (WFE)
                </p>
              </div>
              <Button
                size="sm"
                onClick={handleRunWalkForward}
                disabled={runningWalkForward}
                className="text-xs h-8 gap-1.5 bg-blue-600 hover:bg-blue-500 text-white font-medium"
              >
                <RotateCcw className={`w-3.5 h-3.5 ${runningWalkForward ? 'animate-spin' : ''}`} />
                {runningWalkForward ? 'Validating...' : 'Run Walk-Forward Analysis'}
              </Button>
            </div>

            {walkForwardData && (
              <div className="space-y-4">
                {/* Overfitting Verdict Banner */}
                <div
                  className={`p-4 rounded-lg border ${
                    walkForwardData.overfitting_verdict === 'ROBUST'
                      ? 'bg-emerald-950/20 border-emerald-500/40 text-emerald-300'
                      : walkForwardData.overfitting_verdict === 'SEVERELY_OVERFITTED'
                      ? 'bg-rose-950/20 border-rose-500/40 text-rose-300'
                      : 'bg-amber-950/20 border-amber-500/40 text-amber-300'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="font-bold text-sm uppercase tracking-wider">
                      Verdict: {walkForwardData.overfitting_verdict.replace('_', ' ')}
                    </span>
                    <Badge variant="outline" className="text-xs font-mono">
                      WFE Ratio: {walkForwardData.walk_forward_efficiency_ratio !== null ? formatNum(walkForwardData.walk_forward_efficiency_ratio, 2) : 'N/A'}
                    </Badge>
                  </div>
                  <p className="text-xs leading-relaxed opacity-90">{walkForwardData.verdict_explanation}</p>
                </div>

                {/* Rolling Windows Table */}
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-muted/30 border-b border-border/50 text-muted-foreground font-semibold">
                      <tr>
                        <th className="py-2.5 px-3">Window</th>
                        <th className="py-2.5 px-3">In-Sample Period</th>
                        <th className="py-2.5 px-3 text-right">IS Return</th>
                        <th className="py-2.5 px-3 text-right">IS Trades</th>
                        <th className="py-2.5 px-3">Out-of-Sample Period</th>
                        <th className="py-2.5 px-3 text-right">OOS Return</th>
                        <th className="py-2.5 px-3 text-right">OOS Trades</th>
                        <th className="py-2.5 px-3 text-right">Robustness Ratio</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/40 text-foreground font-mono">
                      {walkForwardData.windows.map((win) => (
                        <tr key={win.window_index} className="hover:bg-muted/20">
                          <td className="py-2.5 px-3 font-bold">Window {win.window_index + 1}</td>
                          <td className="py-2.5 px-3 text-muted-foreground">
                            {new Date(win.train_start).toLocaleDateString()} → {new Date(win.train_end).toLocaleDateString()}
                          </td>
                          <td className="py-2.5 px-3 text-right font-semibold text-emerald-400">
                            {win.in_sample_return_pct >= 0 ? `+${formatNum(win.in_sample_return_pct, 2)}%` : `${formatNum(win.in_sample_return_pct, 2)}%`}
                          </td>
                          <td className="py-2.5 px-3 text-right">{win.in_sample_trades}</td>
                          <td className="py-2.5 px-3 text-muted-foreground">
                            {new Date(win.test_start).toLocaleDateString()} → {new Date(win.test_end).toLocaleDateString()}
                          </td>
                          <td
                            className={`py-2.5 px-3 text-right font-semibold ${
                              win.out_of_sample_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                            }`}
                          >
                            {win.out_of_sample_return_pct >= 0 ? `+${formatNum(win.out_of_sample_return_pct, 2)}%` : `${formatNum(win.out_of_sample_return_pct, 2)}%`}
                          </td>
                          <td className="py-2.5 px-3 text-right">{win.out_of_sample_trades}</td>
                          <td className="py-2.5 px-3 text-right font-bold text-primary">
                            {win.robustness_ratio !== null && win.robustness_ratio !== undefined ? formatNum(win.robustness_ratio, 2) : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {!walkForwardData && (
              <div className="py-12 text-center text-xs text-muted-foreground">
                Click "Run Walk-Forward Analysis" above to execute rolling cross-validation for {selectedSymbol}.
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 3: HISTORICAL PREDICTION EVALUATION */}
      {activeTab === 'predictions' && (
        <div className="space-y-4">
          <Card className="p-4 bg-card/60 border-border/70 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border/40 pb-3">
              <div>
                <h3 className="text-sm font-bold text-foreground">Empirical Prediction Evaluation Audit</h3>
                <p className="text-xs text-muted-foreground">
                  Compares historical Multi-Factor Market Bias scores against realized future prices across multiple horizons
                </p>
              </div>
              <Button
                size="sm"
                onClick={handleRunPredictions}
                disabled={runningPredictions}
                className="text-xs h-8 gap-1.5 bg-blue-600 hover:bg-blue-500 text-white font-medium"
              >
                <Award className={`w-3.5 h-3.5 ${runningPredictions ? 'animate-spin' : ''}`} />
                {runningPredictions ? 'Evaluating...' : 'Audit Prediction Accuracy'}
              </Button>
            </div>

            {predictionData && (
              <div className="space-y-4">
                {/* Accuracy by Horizon Cards */}
                <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
                  {predictionData.accuracy_by_horizon?.map((h) => (
                    <div key={h.horizon} className="p-3 rounded-lg bg-muted/15 border border-border/40 space-y-1 text-center">
                      <span className="text-xs font-bold font-mono text-foreground uppercase">{h.horizon} Horizon</span>
                      <span className="text-xl font-extrabold font-mono text-emerald-400 block">
                        {formatNum(h.directional_accuracy_pct, 1)}%
                      </span>
                      <span className="text-[10px] text-muted-foreground block font-mono">
                        {h.correct_directional} / {h.directional_predictions} Hits
                      </span>
                      <Badge variant="outline" className="text-[9px] py-0 px-1 mt-1">
                        {h.sample_verdict}
                      </Badge>
                    </div>
                  ))}
                </div>

                {/* Overall verdict banner */}
                <div className="p-3 bg-muted/20 border border-border/50 rounded-lg text-xs text-muted-foreground flex items-center justify-between">
                  <span>
                    Total Evaluated Observations: <strong>{predictionData.total_evaluated}</strong> across {predictionData.unique_snapshots_evaluated} snapshots
                  </span>
                  <span className="font-mono text-emerald-400 font-bold">
                    Overall Accuracy: {formatNum(predictionData.overall_directional_accuracy_pct, 1)}%
                  </span>
                </div>
              </div>
            )}

            {!predictionData && (
              <div className="py-12 text-center text-xs text-muted-foreground">
                Click "Audit Prediction Accuracy" above to evaluate empirical accuracy against subsequent market prices.
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 4: DATASETS CATALOG & PROVENANCE */}
      {activeTab === 'datasets' && (
        <div className="space-y-4">
          <Card className="p-4 bg-card/60 border-border/70 space-y-3">
            <div className="flex items-center justify-between border-b border-border/40 pb-2">
              <div>
                <h3 className="text-sm font-bold text-foreground">Registered Historical Datasets</h3>
                <p className="text-xs text-muted-foreground">
                  Authoritative validation catalog detailing candle counts, date ranges, and simulation provenance
                </p>
              </div>
              <Badge variant="neutral" className="text-xs font-mono">
                {datasets.length} Datasets
              </Badge>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/30 border-b border-border/50 text-muted-foreground font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">Dataset Name</th>
                    <th className="py-2.5 px-3">Symbol</th>
                    <th className="py-2.5 px-3">Timeframe</th>
                    <th className="py-2.5 px-3">Start Date</th>
                    <th className="py-2.5 px-3">End Date</th>
                    <th className="py-2.5 px-3 text-right">Candles</th>
                    <th className="py-2.5 px-3 text-center">Gaps</th>
                    <th className="py-2.5 px-3">Provenance</th>
                    <th className="py-2.5 px-3">Data Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40 text-foreground font-mono">
                  {datasets.map((d) => (
                    <tr key={d.id} className="hover:bg-muted/20">
                      <td className="py-2.5 px-3 font-semibold text-primary">{d.dataset_name}</td>
                      <td className="py-2.5 px-3">{d.symbol}</td>
                      <td className="py-2.5 px-3">{d.timeframe}</td>
                      <td className="py-2.5 px-3 text-muted-foreground">
                        {new Date(d.start_timestamp).toLocaleDateString()}
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground">
                        {new Date(d.end_timestamp).toLocaleDateString()}
                      </td>
                      <td className="py-2.5 px-3 text-right font-bold">{d.total_candles.toLocaleString()}</td>
                      <td className="py-2.5 px-3 text-center">
                        {d.has_gaps ? (
                          <span className="text-amber-400 font-bold">{d.gap_count} gaps</span>
                        ) : (
                          <span className="text-emerald-400 font-bold">0 gaps</span>
                        )}
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge variant="warning" className="text-[10px] py-0 px-1">
                          {d.data_provenance}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground">{d.data_source}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
