import React, { useState, useEffect, useCallback } from 'react'
import {
  Activity,
  Layers,
  ShieldAlert,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  Play,
  Square,
  BookOpen,
  Sliders,
  Cpu,
  FileText,
  Calculator,
  Filter,
  Plus,
  Edit2,
  Info,
  ShieldCheck,
  Target,
  Crosshair,
  TrendingUp,
  Clock,
  Lock,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import type {
  StrategyItem,
  StrategySignalItem,
  SimulatedOrderItem,
  SimulatedPositionItem,
  SimulatedTradeItem,
  PortfolioSnapshotResponse,
  StrategyPerformanceResponse,
  TradingJournalEntryItem,
  TradingJournalSummaryResponse,
  OptionsExposureResponse,
  OptionContractSelectionResponse,
  IntradayStrategyConfig,
  IntradayOptionTradeItem,
  OptionsMonitorStatus,
} from '@/types/paperTrading'

type PaperTab = 'positions_orders' | 'intraday_options' | 'strategies_signals' | 'journal' | 'cost_model'

export const PaperTrading: React.FC = () => {
  const [activeTab, setActiveTab] = useState<PaperTab>('positions_orders')

  // Telemetry & Snapshot Data
  const [portfolio, setPortfolio] = useState<PortfolioSnapshotResponse | null>(null)
  const [positions, setPositions] = useState<SimulatedPositionItem[]>([])
  const [orders, setOrders] = useState<SimulatedOrderItem[]>([])
  const [trades, setTrades] = useState<SimulatedTradeItem[]>([])
  const [strategies, setStrategies] = useState<StrategyItem[]>([])
  const [signals, setSignals] = useState<StrategySignalItem[]>([])
  const [journalEntries, setJournalEntries] = useState<TradingJournalEntryItem[]>([])
  const [journalSummary, setJournalSummary] = useState<TradingJournalSummaryResponse | null>(null)

  // Intraday Options Strategy (Stage 2) Telemetry & State
  const [optionsExposure, setOptionsExposure] = useState<OptionsExposureResponse | null>(null)
  const [strategyConfig, setStrategyConfig] = useState<IntradayStrategyConfig | null>(null)
  const [activeOptionTrades, setActiveOptionTrades] = useState<IntradayOptionTradeItem[]>([])
  const [selectedContractResult, setSelectedContractResult] = useState<OptionContractSelectionResponse | null>(null)
  const [selectedUnderlying, setSelectedUnderlying] = useState<string>('NIFTY 50')
  const [directionOverride, setDirectionOverride] = useState<string>('')
  const [selectingContract, setSelectingContract] = useState<boolean>(false)
  const [evaluatingTrades, setEvaluatingTrades] = useState<boolean>(false)
  const [normalTargetInput, setNormalTargetInput] = useState<number>(1500)
  const [monitorStatus, setMonitorStatus] = useState<OptionsMonitorStatus | null>(null)

  // Loading & Action states
  const [refreshing, setRefreshing] = useState<boolean>(false)
  const [actionLoading, setActionLoading] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  // Order Placement Form State
  const [orderSymbol, setOrderSymbol] = useState<string>('NIFTY 50')
  const [orderType, setOrderType] = useState<'MARKET' | 'LIMIT'>('MARKET')
  const [orderDirection, setOrderDirection] = useState<'BUY' | 'SELL'>('BUY')
  const [orderQty, setOrderQty] = useState<number>(25)
  const [orderPrice, setOrderPrice] = useState<string>('')
  const [orderStrategy, setOrderStrategy] = useState<string>('STRAT-ORB-01')

  // Modals
  const [closeModalPosition, setCloseModalPosition] = useState<SimulatedPositionItem | null>(null)
  const [closeQty, setCloseQty] = useState<string>('')
  const [closeReason, setCloseReason] = useState<string>('MANUAL')
  const [showSquareOffModal, setShowSquareOffModal] = useState<boolean>(false)
  const [selectedStrategyPerf, setSelectedStrategyPerf] = useState<StrategyPerformanceResponse | null>(null)
  const [loadingPerf, setLoadingPerf] = useState<boolean>(false)

  // Journal Entry Modal State
  const [showJournalModal, setShowJournalModal] = useState<boolean>(false)
  const [editingJournalEntry, setEditingJournalEntry] = useState<TradingJournalEntryItem | null>(null)
  const [journalForm, setJournalForm] = useState({
    symbol: 'NIFTY 50',
    direction: 'LONG',
    proposed_entry_price: '',
    stop_loss_price: '',
    target_price: '',
    quantity: '25',
    technical_setup_notes: '',
    lessons_learned: '',
    tags: 'BREAKOUT, INTRADAY',
  })

  // Order Book filter
  const [orderStatusFilter, setOrderStatusFilter] = useState<string>('ALL')

  // Fetch all primary paper-trading data
  const fetchAllData = useCallback(async () => {
    try {
      setErrorMessage(null)
      const [
        portRes,
        posRes,
        ordRes,
        tradesRes,
        stratRes,
        sigRes,
        journalRes,
        jSummaryRes,
        exposureRes,
        stratCfgRes,
        optTradesRes,
        monStatusRes,
      ] = await Promise.all([
        apiClient.get<PortfolioSnapshotResponse>('/paper-trading/portfolio'),
        apiClient.get<SimulatedPositionItem[]>('/paper-trading/positions'),
        apiClient.get<SimulatedOrderItem[]>('/paper-trading/orders?limit=100'),
        apiClient.get<SimulatedTradeItem[]>('/paper-trading/trades?limit=50'),
        apiClient.get<StrategyItem[]>('/paper-trading/strategies'),
        apiClient.get<StrategySignalItem[]>('/paper-trading/signals?limit=50'),
        apiClient.get<TradingJournalEntryItem[]>('/operations/journal?limit=50'),
        apiClient.get<TradingJournalSummaryResponse>('/operations/journal/summary'),
        apiClient.get<OptionsExposureResponse>('/paper-trading/options/exposure'),
        apiClient.get<IntradayStrategyConfig>('/paper-trading/options/strategy-config'),
        apiClient.get<IntradayOptionTradeItem[]>('/paper-trading/options/active-trades'),
        apiClient.get<OptionsMonitorStatus>('/paper-trading/options/monitor/status'),
      ])

      setPortfolio(portRes.data)
      setPositions(posRes.data || [])
      setOrders(ordRes.data || [])
      setTrades(tradesRes.data || [])
      setStrategies(stratRes.data || [])
      setSignals(sigRes.data || [])
      setJournalEntries(journalRes.data || [])
      setJournalSummary(jSummaryRes.data)
      setOptionsExposure(exposureRes.data)
      setStrategyConfig(stratCfgRes.data)
      if (stratCfgRes.data?.normal_profit_target) {
        setNormalTargetInput(stratCfgRes.data.normal_profit_target)
      }
      setActiveOptionTrades(optTradesRes.data || [])
      setMonitorStatus(monStatusRes.data)
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to fetch paper trading telemetry')
    } finally {
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    fetchAllData()
  }, [fetchAllData])

  // Real-time polling for options monitor and trades when tab is active
  useEffect(() => {
    if (activeTab !== 'intraday_options') return
    const timer = setInterval(async () => {
      try {
        const [monRes, tradesRes] = await Promise.all([
          apiClient.get<OptionsMonitorStatus>('/paper-trading/options/monitor/status'),
          apiClient.get<IntradayOptionTradeItem[]>('/paper-trading/options/active-trades'),
        ])
        setMonitorStatus(monRes.data)
        setActiveOptionTrades(tradesRes.data || [])
      } catch {
        // Silently tolerate background poll blips
      }
    }, 3000)
    return () => clearInterval(timer)
  }, [activeTab])

  const handleRefresh = () => {
    setRefreshing(true)
    fetchAllData()
  }

  // Submit simulated order
  const handleOrderSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setActionLoading('submit_order')
    setErrorMessage(null)
    setSuccessMessage(null)

    try {
      const payload: Record<string, unknown> = {
        symbol: orderSymbol,
        market_segment: 'NSE_EQUITY_INTRADAY',
        order_type: orderType,
        direction: orderDirection,
        quantity: Number(orderQty),
        strategy_id: orderStrategy || undefined,
      }

      if (orderType === 'LIMIT') {
        const p = parseFloat(orderPrice)
        if (isNaN(p) || p <= 0) {
          throw new Error('Please specify a valid limit price > 0')
        }
        payload.price = p
      }

      const res = await apiClient.post<SimulatedOrderItem>('/paper-trading/orders', payload)
      const newOrder = res.data
      setSuccessMessage(
        `Order ${newOrder.order_id} submitted! Status: ${newOrder.status}${
          newOrder.average_fill_price ? ` @ ₹${newOrder.average_fill_price.toFixed(2)}` : ''
        }`
      )
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Order submission failed')
    } finally {
      setActionLoading(null)
    }
  }

  // Cancel pending order
  const handleCancelOrder = async (orderId: string) => {
    setActionLoading(`cancel_${orderId}`)
    try {
      await apiClient.delete(`/paper-trading/orders/${orderId}`)
      setSuccessMessage(`Order ${orderId} cancelled successfully`)
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to cancel order')
    } finally {
      setActionLoading(null)
    }
  }

  // Close position manually
  const handleClosePosition = async () => {
    if (!closeModalPosition) return
    setActionLoading('close_position')
    setErrorMessage(null)
    setSuccessMessage(null)

    try {
      const payload: Record<string, unknown> = {
        exit_reason: closeReason,
      }
      if (closeQty && parseInt(closeQty) > 0) {
        payload.exit_quantity = parseInt(closeQty)
      }

      const res = await apiClient.post<SimulatedTradeItem>(
        `/paper-trading/positions/${closeModalPosition.position_id}/close`,
        payload
      )
      setSuccessMessage(
        `Position closed! Trade ID: ${res.data.trade_id}, Net P&L: ₹${res.data.net_pnl.toFixed(2)}`
      )
      setCloseModalPosition(null)
      setCloseQty('')
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to close position')
    } finally {
      setActionLoading(null)
    }
  }

  // Emergency EOD Square-Off
  const handleSquareOffAll = async () => {
    setActionLoading('square_off')
    setErrorMessage(null)
    try {
      const res = await apiClient.post<{ status: string; positions_closed: number }>(
        '/paper-trading/positions/square-off'
      )
      setSuccessMessage(`Square-off completed: ${res.data.positions_closed} positions closed.`)
      setShowSquareOffModal(false)
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Square-off failed')
    } finally {
      setActionLoading(null)
    }
  }

  // Evaluate Strategy Signals
  const handleEvaluateSignals = async () => {
    setActionLoading('evaluate_signals')
    setErrorMessage(null)
    try {
      const res = await apiClient.post<StrategySignalItem[]>('/paper-trading/signals/evaluate', {
        force_evaluate: true,
      })
      setSuccessMessage(`Signal evaluation complete: ${res.data.length} active signals identified.`)
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Signal evaluation failed')
    } finally {
      setActionLoading(null)
    }
  }

  // Invalidate Signal
  const handleInvalidateSignal = async (signalId: string) => {
    setActionLoading(`inval_${signalId}`)
    try {
      await apiClient.post(`/paper-trading/signals/${signalId}/invalidate`)
      setSuccessMessage(`Signal ${signalId} invalidated`)
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to invalidate signal')
    } finally {
      setActionLoading(null)
    }
  }

  // Load Strategy Performance
  const handleViewPerformance = async (strategyId: string) => {
    setLoadingPerf(true)
    try {
      const res = await apiClient.get<StrategyPerformanceResponse>(
        `/paper-trading/performance/${strategyId}`
      )
      setSelectedStrategyPerf(res.data)
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to load strategy performance')
    } finally {
      setLoadingPerf(false)
    }
  }

  // Handle Journal Entry Creation/Update
  const handleSaveJournalEntry = async (e: React.FormEvent) => {
    e.preventDefault()
    setActionLoading('save_journal')
    setErrorMessage(null)

    try {
      if (editingJournalEntry) {
        // Update
        await apiClient.put(`/operations/journal/${editingJournalEntry.entry_id}`, {
          lessons_learned: journalForm.lessons_learned,
          tags: journalForm.tags,
        })
        setSuccessMessage(`Journal entry ${editingJournalEntry.entry_id} updated`)
      } else {
        // Create
        await apiClient.post('/operations/journal', {
          symbol: journalForm.symbol,
          direction: journalForm.direction,
          proposed_entry_price: parseFloat(journalForm.proposed_entry_price),
          stop_loss_price: parseFloat(journalForm.stop_loss_price),
          target_price: parseFloat(journalForm.target_price),
          quantity: parseInt(journalForm.quantity) || 25,
          technical_setup_notes: journalForm.technical_setup_notes,
          tags: journalForm.tags,
        })
        setSuccessMessage('New trading journal entry recorded')
      }

      setShowJournalModal(false)
      setEditingJournalEntry(null)
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to save journal entry')
    } finally {
      setActionLoading(null)
    }
  }

  const openEditJournalModal = (entry: TradingJournalEntryItem) => {
    setEditingJournalEntry(entry)
    setJournalForm({
      symbol: entry.symbol,
      direction: entry.direction,
      proposed_entry_price: entry.proposed_entry_price.toString(),
      stop_loss_price: entry.stop_loss_price.toString(),
      target_price: entry.target_price.toString(),
      quantity: entry.quantity.toString(),
      technical_setup_notes: entry.technical_setup_notes || '',
      lessons_learned: entry.lessons_learned || '',
      tags: Array.isArray(entry.tags) ? entry.tags.join(', ') : '',
    })
    setShowJournalModal(true)
  }

  const filteredOrders = orders.filter((o) => {
    if (orderStatusFilter === 'ALL') return true
    return o.status === orderStatusFilter
  })

  // Intraday Options Contract Selection (Stage 2)
  const handleSelectContract = async () => {
    try {
      setSelectingContract(true)
      setErrorMessage(null)
      const res = await apiClient.post<OptionContractSelectionResponse>(
        '/paper-trading/options/select-contract',
        {
          underlying_symbol: selectedUnderlying,
          direction_override: directionOverride || undefined,
        }
      )
      setSelectedContractResult(res.data)
      if (res.data.decision === 'SELECTED') {
        setSuccessMessage(`Contract selected: ${res.data.selected_contract} (${res.data.target_option_type})`)
      }
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to select option contract')
    } finally {
      setSelectingContract(false)
    }
  }

  // Update Configurable Normal Profit Target
  const handleUpdateTarget = async () => {
    try {
      setActionLoading('update_target')
      setErrorMessage(null)
      const res = await apiClient.put<IntradayStrategyConfig>(
        '/paper-trading/options/strategy-config',
        { normal_profit_target: normalTargetInput }
      )
      setStrategyConfig(res.data)
      setSuccessMessage(`Normal profit target updated to ₹${res.data.normal_profit_target.toLocaleString('en-IN')}`)
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to update profit target')
    } finally {
      setActionLoading(null)
    }
  }

  // Evaluate Intraday Risk Exits & Momentum
  const handleEvaluateExits = async () => {
    try {
      setEvaluatingTrades(true)
      setErrorMessage(null)
      const res = await apiClient.post<{ positions_evaluated: number; positions_exited: number }>(
        '/paper-trading/options/evaluate-positions'
      )
      setSuccessMessage(
        `Evaluation complete: ${res.data.positions_evaluated} positions monitored, ${res.data.positions_exited} exits executed.`
      )
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to evaluate position exits')
    } finally {
      setEvaluatingTrades(false)
    }
  }

  // Quick Buy Selected Contract
  const handleBuyOption = async (contractSymbol: string, lotSize: number) => {
    try {
      setActionLoading('buy_option')
      setErrorMessage(null)
      await apiClient.post('/paper-trading/orders', {
        symbol: contractSymbol,
        market_segment: 'NSE_OPTIONS_INTRADAY',
        order_type: 'MARKET',
        direction: 'BUY',
        quantity: lotSize,
        strategy_id: 'INTRADAY_OPTIONS_BUYING',
      })
      setSuccessMessage(`Simulated order executed for ${contractSymbol} x ${lotSize}`)
      fetchAllData()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string }
      setErrorMessage(e.response?.data?.detail || e.message || 'Failed to execute simulated option order')
    } finally {
      setActionLoading(null)
    }
  }

  return (
    <div className="space-y-6">
      {/* 1. Header Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border/40 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <Badge variant="outline" className="border-primary/40 text-primary font-mono text-xs">
              MOD 11
            </Badge>
            <h1 className="text-2xl font-bold tracking-tight text-foreground flex items-center gap-2">
              <Cpu className="h-6 w-6 text-primary" />
              Paper Trading Execution & Strategy Engine
            </h1>
          </div>
          <p className="text-sm text-muted-foreground mt-1">
            Simulated order book, real-time MTM, strategy telemetry, and statutory cost deductions (ESTIMATED_NSE_v2)
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Badge className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center gap-1.5 px-3 py-1">
            <ShieldCheck className="h-3.5 w-3.5" />
            SIMULATED PAPER TRADING
          </Badge>
          <Badge className="bg-blue-500/10 text-blue-400 border border-blue-500/30 text-xs">
            ZERO REAL BROKER
          </Badge>

          <Button
            variant="outline"
            size="sm"
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-1.5 text-xs font-mono"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </Button>

          <Button
            variant="destructive"
            size="sm"
            onClick={() => setShowSquareOffModal(true)}
            disabled={positions.length === 0 || actionLoading === 'square_off'}
            className="flex items-center gap-1.5 text-xs font-semibold bg-rose-600/90 hover:bg-rose-700 text-white"
          >
            <Square className="h-3.5 w-3.5 fill-current" />
            Square-Off All
          </Button>
        </div>
      </div>

      {/* Global Alerts */}
      {errorMessage && (
        <div className="p-3 bg-rose-500/10 border border-rose-500/30 rounded-lg flex items-center justify-between text-xs text-rose-300">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
            <span>{errorMessage}</span>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setErrorMessage(null)} className="h-6 text-xs px-2 text-rose-300">
            Dismiss
          </Button>
        </div>
      )}

      {successMessage && (
        <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 rounded-lg flex items-center justify-between text-xs text-emerald-300">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>{successMessage}</span>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setSuccessMessage(null)} className="h-6 text-xs px-2 text-emerald-300">
            Dismiss
          </Button>
        </div>
      )}

      {/* 2. Hero Portfolio Telemetry Strip */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-3">
        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Total Capital</span>
          <span className="text-lg font-mono font-bold text-foreground">
            ₹{portfolio ? portfolio.total_capital.toLocaleString('en-IN', { maximumFractionDigits: 0 }) : '—'}
          </span>
          <span className="text-[10px] text-muted-foreground font-mono">Baseline ₹5,00,000</span>
        </Card>

        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Available Margin</span>
          <span className="text-lg font-mono font-bold text-foreground">
            ₹{portfolio ? portfolio.available_margin.toLocaleString('en-IN', { maximumFractionDigits: 0 }) : '—'}
          </span>
          <span className="text-[10px] text-emerald-400/80 font-mono">Ready to allocate</span>
        </Card>

        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Allocated Margin</span>
          <span className="text-lg font-mono font-bold text-foreground">
            ₹{portfolio ? portfolio.allocated_margin.toLocaleString('en-IN', { maximumFractionDigits: 0 }) : '—'}
          </span>
          <span className="text-[10px] text-muted-foreground font-mono">In open positions</span>
        </Card>

        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Unrealized MTM</span>
          <span
            className={`text-lg font-mono font-bold ${
              (portfolio?.unrealized_pnl || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {portfolio ? (portfolio.unrealized_pnl >= 0 ? '+' : '') + `₹${portfolio.unrealized_pnl.toFixed(2)}` : '—'}
          </span>
          <span className="text-[10px] text-muted-foreground font-mono">Mark-to-market</span>
        </Card>

        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Realized P&L</span>
          <span
            className={`text-lg font-mono font-bold ${
              (portfolio?.realized_pnl || 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {portfolio ? (portfolio.realized_pnl >= 0 ? '+' : '') + `₹${portfolio.realized_pnl.toFixed(2)}` : '—'}
          </span>
          <span className="text-[10px] text-muted-foreground font-mono">Closed trades today</span>
        </Card>

        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Daily Loss %</span>
          <span
            className={`text-lg font-mono font-bold ${
              (portfolio?.daily_loss_pct || 0) > 2 ? 'text-rose-400' : 'text-foreground'
            }`}
          >
            {portfolio ? `${portfolio.daily_loss_pct.toFixed(2)}%` : '—'}
          </span>
          <span className="text-[10px] text-muted-foreground font-mono">Max gate 3.00%</span>
        </Card>

        <Card className="p-3.5 bg-card/60 border-border/40 flex flex-col justify-between">
          <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Positions / Orders</span>
          <span className="text-lg font-mono font-bold text-foreground">
            {portfolio ? `${portfolio.open_positions_count} / ${portfolio.open_orders_count}` : '—'}
          </span>
          <span className="text-[10px] text-muted-foreground font-mono">
            {portfolio?.total_trades_today || 0} executed trades
          </span>
        </Card>
      </div>

      {/* Notice Banner */}
      <div className="px-4 py-2 bg-muted/20 border border-border/30 rounded-lg flex items-center gap-2 text-xs text-muted-foreground">
        <Info className="h-4 w-4 text-primary shrink-0" />
        <span>
          <strong>Simulated Paper Trading Mode:</strong> All orders undergo 12 pre-trade risk gates (exposure, loss budget, freeze limits). Executions simulate market impact slippage and deduct full statutory Indian costs: flat ₹20 brokerage, STT, 18% GST, and stamp duty.
        </span>
      </div>

      {/* 3. Navigation Tabs */}
      <div className="flex border-b border-border/40 gap-2">
        <button
          onClick={() => setActiveTab('positions_orders')}
          className={`pb-2.5 px-4 text-sm font-medium transition-colors border-b-2 flex items-center gap-2 ${
            activeTab === 'positions_orders'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Layers className="h-4 w-4" />
          Positions & Orders
          <span className="text-xs px-1.5 py-0.2 bg-muted rounded-full font-mono">
            {positions.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('intraday_options')}
          className={`pb-2.5 px-4 text-sm font-medium transition-colors border-b-2 flex items-center gap-2 ${
            activeTab === 'intraday_options'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Target className="h-4 w-4 text-emerald-400" />
          Intraday Options Strategy
          <span className="text-xs px-1.5 py-0.2 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded-full font-mono">
            Stage 2
          </span>
          {activeOptionTrades.length > 0 && (
            <span className="text-xs px-1.5 py-0.2 bg-primary/20 text-primary rounded-full font-mono font-semibold">
              {activeOptionTrades.length} active
            </span>
          )}
        </button>

        <button
          onClick={() => setActiveTab('strategies_signals')}
          className={`pb-2.5 px-4 text-sm font-medium transition-colors border-b-2 flex items-center gap-2 ${
            activeTab === 'strategies_signals'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Sliders className="h-4 w-4" />
          Strategies & Signals
          <span className="text-xs px-1.5 py-0.2 bg-muted rounded-full font-mono">
            {signals.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('journal')}
          className={`pb-2.5 px-4 text-sm font-medium transition-colors border-b-2 flex items-center gap-2 ${
            activeTab === 'journal'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <BookOpen className="h-4 w-4" />
          Trading Journal & Analytics
          <span className="text-xs px-1.5 py-0.2 bg-muted rounded-full font-mono">
            {journalEntries.length}
          </span>
        </button>

        <button
          onClick={() => setActiveTab('cost_model')}
          className={`pb-2.5 px-4 text-sm font-medium transition-colors border-b-2 flex items-center gap-2 ${
            activeTab === 'cost_model'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Calculator className="h-4 w-4" />
          Cost Model & Risk Transparency
        </button>
      </div>

      {/* 4. Tab Content */}

      {/* TAB 1: POSITIONS & ORDERS */}
      {activeTab === 'positions_orders' && (
        <div className="space-y-6">
          {/* Order Placement Form */}
          <Card className="p-5 border-border/40 bg-card/50">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Play className="h-4 w-4 text-primary" />
                Submit Simulated Order
              </h2>
              <Badge variant="outline" className="text-xs font-mono">
                Risk Engine: ACTIVE
              </Badge>
            </div>

            <form onSubmit={handleOrderSubmit} className="grid grid-cols-1 md:grid-cols-7 gap-3">
              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Symbol</label>
                <select
                  value={orderSymbol}
                  onChange={(e) => setOrderSymbol(e.target.value)}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-primary"
                >
                  <option value="NIFTY 50">NIFTY 50</option>
                  <option value="BANK NIFTY">BANK NIFTY</option>
                  <option value="FINNIFTY">FINNIFTY</option>
                  <option value="RELIANCE">RELIANCE</option>
                  <option value="TCS">TCS</option>
                  <option value="INFY">INFY</option>
                  <option value="HDFCBANK">HDFCBANK</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Strategy</label>
                <select
                  value={orderStrategy}
                  onChange={(e) => setOrderStrategy(e.target.value)}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-primary"
                >
                  <option value="STRAT-ORB-01">STRAT-ORB-01</option>
                  <option value="STRAT-MEAN-02">STRAT-MEAN-02</option>
                  <option value="STRAT-MOM-03">STRAT-MOM-03</option>
                  <option value="">MANUAL</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Direction</label>
                <div className="grid grid-cols-2 gap-1 bg-background border border-border/60 rounded p-0.5">
                  <button
                    type="button"
                    onClick={() => setOrderDirection('BUY')}
                    className={`text-xs py-1 rounded font-semibold transition-colors ${
                      orderDirection === 'BUY' ? 'bg-emerald-500/20 text-emerald-400' : 'text-muted-foreground'
                    }`}
                  >
                    BUY
                  </button>
                  <button
                    type="button"
                    onClick={() => setOrderDirection('SELL')}
                    className={`text-xs py-1 rounded font-semibold transition-colors ${
                      orderDirection === 'SELL' ? 'bg-rose-500/20 text-rose-400' : 'text-muted-foreground'
                    }`}
                  >
                    SELL
                  </button>
                </div>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Order Type</label>
                <select
                  value={orderType}
                  onChange={(e) => setOrderType(e.target.value as 'MARKET' | 'LIMIT')}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-primary"
                >
                  <option value="MARKET">MARKET</option>
                  <option value="LIMIT">LIMIT</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Quantity</label>
                <input
                  type="number"
                  min="1"
                  step="1"
                  value={orderQty}
                  onChange={(e) => setOrderQty(Math.max(1, parseInt(e.target.value) || 1))}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-primary"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">
                  Limit Price (₹) {orderType === 'MARKET' ? '(N/A)' : ''}
                </label>
                <input
                  type="number"
                  step="0.05"
                  disabled={orderType === 'MARKET'}
                  placeholder={orderType === 'MARKET' ? 'Market execution' : '24350.00'}
                  value={orderPrice}
                  onChange={(e) => setOrderPrice(e.target.value)}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-primary disabled:opacity-40"
                />
              </div>

              <div className="flex items-end">
                <Button
                  type="submit"
                  disabled={actionLoading === 'submit_order'}
                  className="w-full text-xs font-semibold h-[34px] bg-primary hover:bg-primary/90 text-primary-foreground"
                >
                  {actionLoading === 'submit_order' ? (
                    <RefreshCw className="h-3.5 w-3.5 animate-spin mr-1.5" />
                  ) : (
                    <Play className="h-3.5 w-3.5 mr-1.5" />
                  )}
                  Submit Order
                </Button>
              </div>
            </form>
          </Card>

          {/* Open Positions Section */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Activity className="h-4 w-4 text-emerald-400" />
                Active Open Positions
                <Badge variant="neutral" className="font-mono text-xs">
                  {positions.length}
                </Badge>
              </h2>
            </div>

            {positions.length === 0 ? (
              <Card className="p-8 text-center bg-card/40 border-border/40">
                <Activity className="h-8 w-8 text-muted-foreground/40 mx-auto mb-2" />
                <p className="text-sm font-medium text-muted-foreground">No open paper positions</p>
                <p className="text-xs text-muted-foreground/70 mt-1">
                  Submit an order above or evaluate strategy signals to enter simulated trades.
                </p>
              </Card>
            ) : (
              <div className="overflow-x-auto border border-border/40 rounded-lg">
                <table className="w-full text-xs text-left">
                  <thead className="bg-muted/40 font-mono text-muted-foreground border-b border-border/40">
                    <tr>
                      <th className="py-2 px-3">Position ID</th>
                      <th className="py-2 px-3">Symbol</th>
                      <th className="py-2 px-3">Direction</th>
                      <th className="py-2 px-3 text-right">Qty</th>
                      <th className="py-2 px-3 text-right">Avg Entry</th>
                      <th className="py-2 px-3 text-right">CMP</th>
                      <th className="py-2 px-3 text-right">Unrealized P&L</th>
                      <th className="py-2 px-3 text-right">Stop Loss</th>
                      <th className="py-2 px-3 text-right">Target</th>
                      <th className="py-2 px-3 text-center">Trailing Stop</th>
                      <th className="py-2 px-3 text-center">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/20 font-mono">
                    {positions.map((pos) => {
                      const isProfit = pos.unrealized_pnl >= 0
                      return (
                        <tr key={pos.position_id} className="hover:bg-muted/20">
                          <td className="py-2.5 px-3 font-semibold text-foreground">{pos.position_id}</td>
                          <td className="py-2.5 px-3 font-semibold">{pos.symbol}</td>
                          <td className="py-2.5 px-3">
                            <Badge
                              className={`text-[10px] px-1.5 py-0 font-semibold ${
                                pos.direction === 'BUY'
                                  ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                                  : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                              }`}
                            >
                              {pos.direction}
                            </Badge>
                          </td>
                          <td className="py-2.5 px-3 text-right">{pos.quantity}</td>
                          <td className="py-2.5 px-3 text-right">₹{pos.average_entry_price.toFixed(2)}</td>
                          <td className="py-2.5 px-3 text-right font-semibold">₹{pos.current_market_price.toFixed(2)}</td>
                          <td className={`py-2.5 px-3 text-right font-bold ${isProfit ? 'text-emerald-400' : 'text-rose-400'}`}>
                            {isProfit ? '+' : ''}₹{pos.unrealized_pnl.toFixed(2)}
                          </td>
                          <td className="py-2.5 px-3 text-right text-rose-300">₹{pos.stop_loss_price.toFixed(2)}</td>
                          <td className="py-2.5 px-3 text-right text-emerald-300">₹{pos.target_price.toFixed(2)}</td>
                          <td className="py-2.5 px-3 text-center">
                            {pos.trailing_stop_enabled ? (
                              <Badge variant="outline" className="text-[10px] border-emerald-500/30 text-emerald-400">
                                ACTIVE ({pos.trailing_stop_distance} pts)
                              </Badge>
                            ) : (
                              <span className="text-muted-foreground/60">—</span>
                            )}
                          </td>
                          <td className="py-2.5 px-3 text-center">
                            <Button
                              variant="destructive"
                              size="sm"
                              onClick={() => {
                                setCloseModalPosition(pos)
                                setCloseQty(pos.quantity.toString())
                              }}
                              className="h-6 px-2 text-[11px] font-mono bg-rose-600/80 hover:bg-rose-700 text-white"
                            >
                              Close
                            </Button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Order Book Section */}
          <div className="space-y-3">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <FileText className="h-4 w-4 text-primary" />
                Simulated Order Book
                <Badge variant="neutral" className="font-mono text-xs">
                  {filteredOrders.length}
                </Badge>
              </h2>

              <div className="flex items-center gap-1.5 text-xs">
                <span className="text-muted-foreground flex items-center gap-1">
                  <Filter className="h-3 w-3" /> Status:
                </span>
                {['ALL', 'FILLED', 'PENDING', 'CANCELLED', 'REJECTED'].map((st) => (
                  <button
                    key={st}
                    onClick={() => setOrderStatusFilter(st)}
                    className={`px-2 py-0.5 rounded text-[11px] font-mono transition-colors ${
                      orderStatusFilter === st
                        ? 'bg-primary text-primary-foreground font-semibold'
                        : 'bg-muted/40 text-muted-foreground hover:bg-muted'
                    }`}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            {filteredOrders.length === 0 ? (
              <Card className="p-8 text-center bg-card/40 border-border/40">
                <FileText className="h-8 w-8 text-muted-foreground/40 mx-auto mb-2" />
                <p className="text-sm font-medium text-muted-foreground">No orders matching filter</p>
              </Card>
            ) : (
              <div className="overflow-x-auto border border-border/40 rounded-lg max-h-96">
                <table className="w-full text-xs text-left">
                  <thead className="bg-muted/40 font-mono text-muted-foreground border-b border-border/40 sticky top-0">
                    <tr>
                      <th className="py-2 px-3">Order ID</th>
                      <th className="py-2 px-3">Time</th>
                      <th className="py-2 px-3">Symbol</th>
                      <th className="py-2 px-3">Type</th>
                      <th className="py-2 px-3">Side</th>
                      <th className="py-2 px-3 text-right">Qty</th>
                      <th className="py-2 px-3">Status</th>
                      <th className="py-2 px-3 text-right">Avg Fill</th>
                      <th className="py-2 px-3 text-right">Costs</th>
                      <th className="py-2 px-3 text-right">Slippage</th>
                      <th className="py-2 px-3">Notes / Rejection</th>
                      <th className="py-2 px-3 text-center">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/20 font-mono">
                    {filteredOrders.map((ord) => (
                      <tr key={ord.order_id} className="hover:bg-muted/20">
                        <td className="py-2 px-3 font-semibold text-foreground">{ord.order_id}</td>
                        <td className="py-2 px-3 text-muted-foreground text-[11px]">
                          {ord.submitted_at ? new Date(ord.submitted_at).toLocaleTimeString() : '—'}
                        </td>
                        <td className="py-2 px-3 font-semibold">{ord.symbol}</td>
                        <td className="py-2 px-3 text-muted-foreground">{ord.order_type}</td>
                        <td className="py-2 px-3">
                          <span
                            className={`font-bold ${
                              ord.direction === 'BUY' ? 'text-emerald-400' : 'text-rose-400'
                            }`}
                          >
                            {ord.direction}
                          </span>
                        </td>
                        <td className="py-2 px-3 text-right">{ord.quantity}</td>
                        <td className="py-2 px-3">
                          <Badge
                            className={`text-[10px] px-1.5 py-0 font-semibold ${
                              ord.status === 'FILLED'
                                ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                                : ord.status === 'REJECTED'
                                ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                                : ord.status === 'PENDING'
                                ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                                : 'bg-muted text-muted-foreground'
                            }`}
                          >
                            {ord.status}
                          </Badge>
                        </td>
                        <td className="py-2 px-3 text-right">
                          {ord.average_fill_price ? `₹${ord.average_fill_price.toFixed(2)}` : '—'}
                        </td>
                        <td className="py-2 px-3 text-right text-muted-foreground">
                          {ord.costs_incurred > 0 ? `₹${ord.costs_incurred.toFixed(2)}` : '₹0.00'}
                        </td>
                        <td className="py-2 px-3 text-right text-muted-foreground">
                          {ord.slippage_incurred > 0 ? `₹${ord.slippage_incurred.toFixed(2)}` : '0 bps'}
                        </td>
                        <td className="py-2 px-3 text-rose-400/90 max-w-xs truncate">
                          {ord.rejection_reason || '—'}
                        </td>
                        <td className="py-2 px-3 text-center">
                          {ord.status === 'PENDING' && (
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => handleCancelOrder(ord.order_id)}
                              className="h-6 px-2 text-[11px] text-rose-400 hover:text-rose-300"
                            >
                              Cancel
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: INTRADAY OPTIONS STRATEGY (STAGE 2) */}
      {activeTab === 'intraday_options' && (
        <div className="space-y-6">
          {/* 1. Capital Allocation & Monetary Guardrails */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            {/* 1.1 ₹30,000 Exposure Cap */}
            <Card className="p-4 border-border/40 bg-card/60 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
                  <span className="font-medium flex items-center gap-1.5">
                    <Target className="h-3.5 w-3.5 text-emerald-400" />
                    Simultaneous Premium Exposure
                  </span>
                  <Badge variant="outline" className="text-[10px] font-mono border-emerald-500/30 text-emerald-400">
                    STAGE 1 & 2
                  </Badge>
                </div>
                <div className="text-xl font-bold font-mono tracking-tight text-foreground">
                  ₹{(optionsExposure?.total_committed_exposure ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </div>
                <div className="text-xs text-muted-foreground mt-0.5">
                  of ₹{(optionsExposure?.max_allowed_exposure ?? 30000).toLocaleString('en-IN')} Cap
                </div>
              </div>

              <div className="mt-3">
                <div className="flex justify-between text-[11px] font-mono text-muted-foreground mb-1">
                  <span>Available: ₹{(optionsExposure?.available_exposure ?? 30000).toLocaleString('en-IN', { minimumFractionDigits: 2 })}</span>
                  <span>
                    {optionsExposure
                      ? Math.round((optionsExposure.total_committed_exposure / optionsExposure.max_allowed_exposure) * 100)
                      : 0}%
                  </span>
                </div>
                <div className="h-1.5 w-full bg-muted rounded-full overflow-hidden">
                  <div
                    className={`h-full transition-all duration-300 ${
                      (optionsExposure?.total_committed_exposure ?? 0) > 25000
                        ? 'bg-rose-500'
                        : (optionsExposure?.total_committed_exposure ?? 0) > 15000
                        ? 'bg-amber-500'
                        : 'bg-emerald-500'
                    }`}
                    style={{
                      width: `${Math.min(
                        100,
                        optionsExposure
                          ? (optionsExposure.total_committed_exposure / optionsExposure.max_allowed_exposure) * 100
                          : 0
                      )}%`,
                    }}
                  />
                </div>
                <div className="text-[10px] text-muted-foreground/80 mt-1 flex justify-between">
                  <span>Positions: ₹{(optionsExposure?.positions_exposure ?? 0).toFixed(2)}</span>
                  <span>Pending: ₹{(optionsExposure?.orders_reserved_exposure ?? 0).toFixed(2)}</span>
                </div>
              </div>
            </Card>

            {/* 1.2 Planned Hard Loss Threshold */}
            <Card className="p-4 border-border/40 bg-card/60 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
                  <span className="font-medium flex items-center gap-1.5 text-rose-400">
                    <Lock className="h-3.5 w-3.5" />
                    Planned Hard Loss
                  </span>
                  <Badge variant="outline" className="text-[10px] font-mono border-rose-500/30 text-rose-400">
                    LOCKED INVARIANT
                  </Badge>
                </div>
                <div className="text-xl font-bold font-mono tracking-tight text-rose-400">
                  -₹500.00
                </div>
                <div className="text-xs text-muted-foreground mt-0.5">
                  Per-trade planned monetary stop
                </div>
              </div>
              <p className="text-[11px] text-muted-foreground mt-3 leading-tight">
                Strict hard-loss threshold. Cannot be widened or overridden by AI, bias, or trailing stop. Market gaps recorded transparently.
              </p>
            </Card>

            {/* 1.3 Normal Profit Target */}
            <Card className="p-4 border-border/40 bg-card/60 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
                  <span className="font-medium flex items-center gap-1.5 text-emerald-400">
                    <TrendingUp className="h-3.5 w-3.5" />
                    Normal Profit Target
                  </span>
                  <Badge variant="outline" className="text-[10px] font-mono border-emerald-500/30 text-emerald-400">
                    CONFIGURABLE
                  </Badge>
                </div>
                <div className="text-xl font-bold font-mono tracking-tight text-emerald-400">
                  +₹{(strategyConfig?.normal_profit_target ?? 1500).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </div>
                <div className="text-xs text-muted-foreground mt-0.5">
                  Target range: ₹1,000 – ₹2,000
                </div>
              </div>

              <div className="mt-3 flex items-center gap-2">
                <input
                  type="number"
                  step="100"
                  min="1000"
                  max="2000"
                  value={normalTargetInput}
                  onChange={(e) => setNormalTargetInput(Number(e.target.value))}
                  className="w-24 px-2 py-1 text-xs font-mono bg-background border border-border/60 rounded focus:outline-none focus:ring-1 focus:ring-primary"
                />
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleUpdateTarget}
                  disabled={actionLoading === 'update_target'}
                  className="text-xs px-2 py-1 h-7"
                >
                  Save
                </Button>
              </div>
            </Card>

            {/* 1.4 Exceptional Momentum & Cutoffs */}
            <Card className="p-4 border-border/40 bg-card/60 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between text-xs text-muted-foreground mb-1">
                  <span className="font-medium flex items-center gap-1.5 text-purple-400">
                    <Clock className="h-3.5 w-3.5" />
                    Momentum & Cutoffs
                  </span>
                  <Badge variant="outline" className="text-[10px] font-mono border-purple-500/30 text-purple-400">
                    AUTOMATED
                  </Badge>
                </div>
                <div className="text-sm font-semibold text-foreground flex items-center gap-2">
                  <span>Cap: <strong className="font-mono text-purple-400">+₹4,000.00</strong></span>
                  <span className="text-muted-foreground">•</span>
                  <span>Trail: <strong className="text-emerald-400 font-mono">15 pts</strong></span>
                </div>
                <div className="text-[11px] text-muted-foreground mt-1">
                  Trailing stop ratchets strictly higher (favourable direction only).
                </div>
              </div>

              <div className="mt-3 pt-2 border-t border-border/30 flex justify-between text-[11px] text-muted-foreground font-mono">
                <span>Entry Cutoff: <strong className="text-foreground">15:00 IST</strong></span>
                <span>Square-Off: <strong className="text-foreground">15:15 IST</strong></span>
              </div>
            </Card>
          </div>

          {/* 2. Directional Option Contract Selector */}
          <Card className="p-5 border-border/40 bg-card/50">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-base font-semibold flex items-center gap-2">
                  <Crosshair className="h-4 w-4 text-primary" />
                  Directional Signal-to-Option Selection
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Converts validated market bias into eligible ATM/OTM options (0.40–0.55 delta target). Rejects neutral signals & commodities.
                </p>
              </div>
              <Badge variant="neutral" className="text-xs font-mono">
                Model: Black-Scholes Greeks
              </Badge>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Underlying Instrument</label>
                <select
                  value={selectedUnderlying}
                  onChange={(e) => setSelectedUnderlying(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs bg-background border border-border/60 rounded focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="NIFTY 50">NIFTY 50 (Index)</option>
                  <option value="BANK NIFTY">BANK NIFTY (Index)</option>
                  <option value="RELIANCE">RELIANCE (NSE Stock)</option>
                  <option value="TCS">TCS (NSE Stock)</option>
                  <option value="CRUDEOIL">CRUDEOIL (MCX Commodity - Unsupported)</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Directional Bias Mode</label>
                <select
                  value={directionOverride}
                  onChange={(e) => setDirectionOverride(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs bg-background border border-border/60 rounded focus:outline-none focus:ring-1 focus:ring-primary"
                >
                  <option value="">Auto (Evaluate Live Market Bias)</option>
                  <option value="BULLISH">Force BULLISH (Test CE Selection)</option>
                  <option value="BEARISH">Force BEARISH (Test PE Selection)</option>
                  <option value="NEUTRAL">Force NEUTRAL (Test NO TRADE Rejection)</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Target Delta Range</label>
                <div className="px-3 py-1.5 text-xs font-mono bg-muted/30 border border-border/40 rounded text-muted-foreground">
                  0.40 – 0.55 (ATM / Slight OTM)
                </div>
              </div>

              <div>
                <Button
                  onClick={handleSelectContract}
                  disabled={selectingContract}
                  className="w-full text-xs font-medium flex items-center justify-center gap-1.5"
                >
                  <Crosshair className={`h-3.5 w-3.5 ${selectingContract ? 'animate-spin' : ''}`} />
                  {selectingContract ? 'Selecting...' : 'Select Eligible Option'}
                </Button>
              </div>
            </div>

            {/* Selection Results Card */}
            {selectedContractResult && (
              <div className="mt-4 pt-4 border-t border-border/30">
                {selectedContractResult.decision === 'SELECTED' ? (
                  <div className="p-4 bg-emerald-500/5 border border-emerald-500/20 rounded-lg">
                    <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-3">
                      <div className="flex items-center gap-3">
                        <Badge
                          className={
                            selectedContractResult.target_option_type === 'CE'
                              ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 text-xs font-mono font-bold px-2.5 py-1'
                              : 'bg-rose-500/20 text-rose-400 border border-rose-500/40 text-xs font-mono font-bold px-2.5 py-1'
                          }
                        >
                          {selectedContractResult.target_option_type === 'CE' ? 'CALL (CE)' : 'PUT (PE)'}
                        </Badge>
                        <span className="text-lg font-bold font-mono text-foreground">
                          {selectedContractResult.selected_contract}
                        </span>
                        <Badge variant="outline" className="text-xs font-mono">
                          Strike: ₹{selectedContractResult.strike?.toLocaleString('en-IN')}
                        </Badge>
                      </div>

                      <div className="flex items-center gap-2">
                        <Badge variant="outline" className="text-xs font-mono">
                          Δ {selectedContractResult.delta?.toFixed(3)}
                        </Badge>
                        <Badge variant="outline" className="text-xs font-mono">
                          LTP: ₹{selectedContractResult.ltp?.toFixed(2)}
                        </Badge>
                        <Badge variant="outline" className="text-xs font-mono">
                          Lot: {selectedContractResult.lot_size}
                        </Badge>
                        <Button
                          size="sm"
                          onClick={() =>
                            handleBuyOption(
                              selectedContractResult.selected_contract!,
                              selectedContractResult.lot_size!
                            )
                          }
                          disabled={actionLoading === 'buy_option'}
                          className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white flex items-center gap-1.5"
                        >
                          <Play className="h-3 w-3 fill-current" />
                          Simulate Buy (1 Lot)
                        </Button>
                      </div>
                    </div>

                    <div className="text-xs text-muted-foreground bg-background/50 p-3 rounded border border-border/30">
                      <strong>Selection Rationale:</strong> {selectedContractResult.selection_rationale}
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center gap-2 text-[11px] font-mono">
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Master: {selectedContractResult.instrument_master_verified ? 'VERIFIED (MASTER)' : 'UNREGISTERED (SYNTHETIC)'}
                      </Badge>
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Type: {selectedContractResult.is_synthetic ? 'SYNTHETIC' : 'OFFICIAL SEED'}
                      </Badge>
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Price Source: {selectedContractResult.price_source || selectedContractResult.premium_source}
                      </Badge>
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Freshness: {selectedContractResult.quote_freshness || 'FRESH (<1.0s)'}
                      </Badge>
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Provenance: {selectedContractResult.data_source_provenance || selectedContractResult.data_provenance} ({selectedContractResult.exchange_provenance || 'NSE_SIMULATED_NO_BROKER'})
                      </Badge>
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Expiry: {selectedContractResult.expiry || 'Near Session'} ({selectedContractResult.expiry_validation_status || 'VALID_ACTIVE_EXPIRY'})
                      </Badge>
                      <Badge variant="outline" className="border-border/40 text-[10px]">
                        Total Premium: ₹{((selectedContractResult.ltp || 0) * (selectedContractResult.lot_size || 25)).toFixed(2)}
                      </Badge>
                    </div>
                    <div className="mt-1 text-[10px] text-muted-foreground/70 font-mono italic">
                      * Execution and prices are strictly simulated (NO_BROKER). Master verification confirms metadata registration, not live exchange fills.
                    </div>
                  </div>
                ) : (
                  <div className="p-4 bg-amber-500/10 border border-amber-500/20 rounded-lg text-xs">
                    <div className="flex items-center gap-2 font-semibold text-amber-400 mb-1">
                      <AlertTriangle className="h-4 w-4 shrink-0" />
                      Trade Rejected: {selectedContractResult.status}
                    </div>
                    <p className="text-muted-foreground mb-2">
                      {selectedContractResult.selection_rationale}
                    </p>
                    {selectedContractResult.rejection_reasons?.length > 0 && (
                      <ul className="list-disc pl-5 space-y-1 text-muted-foreground/80 font-mono text-[11px]">
                        {selectedContractResult.rejection_reasons.map((r, idx) => (
                          <li key={idx}>{r}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            )}
          </Card>

          {/* Stage 2.5: Automated Intraday Paper-Trade Monitoring & Protection Panel */}
          <Card className="p-4 border-border/40 bg-card/40 space-y-3">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 pb-2 border-b border-border/30">
              <div className="flex items-center gap-2.5">
                <div className="p-1.5 rounded-md bg-primary/10 border border-primary/20 text-primary">
                  <Cpu className="h-4 w-4" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-semibold text-foreground">
                      Automated Intraday Options Monitoring & Protection
                    </h3>
                    {monitorStatus?.status === 'RUNNING' && (
                      <span className="flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                        <span className="relative flex h-2 w-2">
                          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                          <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
                        </span>
                        RUNNING (ACTIVE LEADER)
                      </span>
                    )}
                    {monitorStatus?.status === 'STANDBY' && (
                      <span className="flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-blue-500/15 text-blue-400 border border-blue-500/30">
                        STANDBY FOLLOWER
                      </span>
                    )}
                    {monitorStatus?.status === 'DEGRADED' && (
                      <span className="flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-amber-500/15 text-amber-400 border border-amber-500/30">
                        <AlertTriangle className="h-3 w-3" />
                        DEGRADED (STALE FEED)
                      </span>
                    )}
                    {monitorStatus?.status === 'STOPPED' && (
                      <span className="px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-destructive/15 text-destructive border border-destructive/30">
                        STOPPED
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-0.5 font-mono">
                    Autonomous worker: {monitorStatus?.worker_id || 'opt_mon'} | Multi-Process Safe | Evaluates without UI interaction
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 text-xs font-mono">
                <Badge variant="outline" className="border-border/40 text-[11px] gap-1">
                  <Clock className="h-3 w-3 text-muted-foreground" />
                  Cadence: {monitorStatus?.monitoring_interval_seconds ?? 2.0}s loop (ticks: {monitorStatus?.price_refresh_cadence_seconds ?? 1.0}s)
                </Badge>
                <Badge variant="outline" className="border-border/40 text-[11px] gap-1">
                  Threshold: {monitorStatus?.stale_threshold_seconds ?? 10.0}s
                </Badge>
                <Badge variant="outline" className="border-border/40 text-[11px] gap-1">
                  Data: {monitorStatus?.data_provenance ?? 'SIMULATED'} ({monitorStatus?.data_freshness_status ?? 'FRESH'})
                </Badge>
              </div>
            </div>

            {/* Stale Feed Warning Banner if DEGRADED or AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE */}
            {(monitorStatus?.status === 'DEGRADED' || monitorStatus?.exit_protection_status === 'AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE' || monitorStatus?.stale_feed_warning) && (
              <div className="p-3 bg-rose-500/10 border border-rose-500/30 rounded-lg text-xs flex items-start gap-2.5 text-rose-400">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <div className="font-bold flex items-center gap-2">
                    <span>⚠️ AUTOMATIC EXIT PROTECTION UNAVAILABLE</span>
                    <Badge variant="outline" className="border-rose-500/40 text-[10px] bg-rose-500/20 text-rose-300">
                      EXITS SUSPENDED
                    </Badge>
                  </div>
                  <div className="text-[11px] text-rose-300/90">
                    {monitorStatus?.stale_feed_warning || 'Market data feed is interrupted or quote age exceeds 10s. Automated exits are suspended to prevent liquidating positions at invalid prices. Displayed prices reflect last known quotes, NOT current executable prices.'}
                  </div>
                  {monitorStatus?.affected_positions && monitorStatus.affected_positions.length > 0 && (
                    <div className="text-[11px] font-mono text-rose-200 mt-0.5">
                      <strong>Affected Positions (Protected):</strong> {monitorStatus.affected_positions.join(', ')}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Operational Telemetry Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-1">
              <div className="p-2.5 rounded-lg bg-card/60 border border-border/30">
                <span className="text-[10px] font-mono text-muted-foreground block uppercase">Monitored Positions</span>
                <span className="text-base font-semibold font-mono text-foreground">
                  {monitorStatus?.open_positions_monitored ?? activeOptionTrades.length}
                </span>
                <span className="text-[10px] text-muted-foreground block mt-0.5">
                  Exits Total: {monitorStatus?.positions_exited_total ?? 0}
                </span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/30">
                <span className="text-[10px] font-mono text-muted-foreground block uppercase">Planned Hard Loss</span>
                <span className="text-base font-semibold font-mono text-rose-400">
                  -₹{(monitorStatus?.active_rules.planned_per_trade_loss ?? 500).toFixed(2)}
                </span>
                <span className="text-[10px] text-rose-400/80 block mt-0.5">
                  Locked Invariant
                </span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/30">
                <span className="text-[10px] font-mono text-muted-foreground block uppercase">Targets & Cap</span>
                <span className="text-sm font-semibold font-mono text-emerald-400 block">
                  +₹{(monitorStatus?.active_rules.normal_profit_target ?? 1500).toFixed(0)} / +₹{(monitorStatus?.active_rules.exceptional_profit_cap ?? 4000).toFixed(0)}
                </span>
                <span className="text-[10px] text-muted-foreground block mt-0.5">
                  Normal / Momentum Cap
                </span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/30">
                <span className="text-[10px] font-mono text-muted-foreground block uppercase">Session & Cutoffs</span>
                <span className="text-xs font-semibold font-mono text-foreground block truncate">
                  {monitorStatus?.session_status || 'REGULAR'}
                </span>
                <span className="text-[10px] text-muted-foreground block mt-0.5">
                  Entry: {monitorStatus?.active_rules.entry_cutoff_ist ?? '15:00'} | Cutoff: {monitorStatus?.active_rules.exit_cutoff_ist ?? '15:15'} IST
                </span>
              </div>
            </div>

            {/* Latest Automated Trigger Banner if any */}
            {monitorStatus?.latest_trigger && (
              <div className="p-2.5 rounded bg-muted/20 border border-border/30 text-xs flex items-center justify-between font-mono">
                <span className="text-muted-foreground flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                  Latest Autonomous Exit:
                  <strong className="text-foreground">{monitorStatus.latest_trigger.symbol}</strong>
                  via
                  <Badge variant="neutral" className="text-[10px]">
                    {monitorStatus.latest_trigger.exit_reason}
                  </Badge>
                </span>
                <span className={monitorStatus.latest_trigger.net_pnl >= 0 ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                  Net P&L: ₹{monitorStatus.latest_trigger.net_pnl.toFixed(2)}
                </span>
              </div>
            )}
          </Card>

          {/* 3. Active Intraday Option Positions & Trade Management Table */}
          <div className="space-y-3">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold flex items-center gap-2">
                  <Activity className="h-4 w-4 text-primary" />
                  Active Intraday Option Positions
                  <Badge variant="neutral" className="font-mono text-xs">
                    {activeOptionTrades.length}
                  </Badge>
                </h2>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Real-time MTM evaluation, net P&L after ESTIMATED_NSE_v2 costs, trailing stop ratchets, and protective exits
                </p>
              </div>

              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleEvaluateExits}
                  disabled={evaluatingTrades}
                  className="flex items-center gap-1.5 text-xs font-mono"
                  title="Supervised manual evaluation for test triggers"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${evaluatingTrades ? 'animate-spin' : ''}`} />
                  Evaluate Now (Supervised Test)
                </Button>
              </div>
            </div>

            {activeOptionTrades.length === 0 ? (
              <Card className="p-8 text-center border-border/40 bg-card/40">
                <Info className="h-8 w-8 text-muted-foreground mx-auto mb-2 opacity-50" />
                <h3 className="text-sm font-semibold text-foreground">No Active Intraday Option Positions</h3>
                <p className="text-xs text-muted-foreground mt-1 max-w-md mx-auto">
                  Select an eligible CE or PE contract above and submit a simulated BUY order. Long option positions will be monitored here with ₹500 hard loss protection and trailing stops.
                </p>
              </Card>
            ) : (
              <div className="border border-border/40 rounded-lg overflow-x-auto bg-card/40">
                <table className="w-full text-xs text-left">
                  <thead className="bg-muted/30 border-b border-border/40 font-mono text-muted-foreground uppercase text-[10px]">
                    <tr>
                      <th className="py-2.5 px-3">Symbol</th>
                      <th className="py-2.5 px-3">Type</th>
                      <th className="py-2.5 px-3 text-right">Qty</th>
                      <th className="py-2.5 px-3 text-right">Entry Premium</th>
                      <th className="py-2.5 px-3 text-right">CMP</th>
                      <th className="py-2.5 px-3 text-right">Gross P&L</th>
                      <th className="py-2.5 px-3 text-right">Costs (NSE_v2)</th>
                      <th className="py-2.5 px-3 text-right">Net P&L</th>
                      <th className="py-2.5 px-3 text-center">Trade Mode</th>
                      <th className="py-2.5 px-3 text-right">Trailing Stop</th>
                      <th className="py-2.5 px-3 text-center">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/20 font-mono">
                    {activeOptionTrades.map((pos) => {
                      const isProfit = pos.net_pnl >= 0
                      return (
                        <tr key={pos.position_id} className="hover:bg-muted/10 transition-colors">
                          <td className="py-2 px-3 font-semibold text-foreground">
                            {pos.symbol}
                          </td>
                          <td className="py-2 px-3">
                            <Badge
                              className={
                                pos.option_type === 'CE'
                                  ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 text-[10px] px-1.5'
                                  : 'bg-rose-500/10 text-rose-400 border border-rose-500/30 text-[10px] px-1.5'
                              }
                            >
                              {pos.option_type}
                            </Badge>
                          </td>
                          <td className="py-2 px-3 text-right font-medium">{pos.quantity}</td>
                          <td className="py-2 px-3 text-right">₹{pos.entry_price.toFixed(2)}</td>
                          <td className="py-2 px-3 text-right font-semibold">
                            {pos.safety_status === 'STALE_DATA_PROTECTED' ? (
                              <div className="flex flex-col items-end">
                                <span className="text-amber-400 font-mono">₹{pos.current_market_price.toFixed(2)}</span>
                                <span className="text-[9px] text-amber-400/80 uppercase font-mono">Last Valid (Stale)</span>
                              </div>
                            ) : (
                              <span>₹{pos.current_market_price.toFixed(2)}</span>
                            )}
                          </td>
                          <td className={`py-2 px-3 text-right ${pos.gross_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                            {pos.gross_pnl >= 0 ? '+' : ''}₹{pos.gross_pnl.toFixed(2)}
                          </td>
                          <td className="py-2 px-3 text-right text-muted-foreground">
                            ₹{pos.total_costs.toFixed(2)}
                          </td>
                          <td className={`py-2 px-3 text-right font-bold text-sm ${isProfit ? 'text-emerald-400' : 'text-rose-400'}`}>
                            {isProfit ? '+' : ''}₹{pos.net_pnl.toFixed(2)}
                          </td>
                          <td className="py-2 px-3 text-center">
                            {pos.safety_status === 'STALE_DATA_PROTECTED' ? (
                              <Badge className="bg-amber-500/20 text-amber-300 border border-amber-500/40 text-[10px]">
                                STALE PROTECTED
                              </Badge>
                            ) : pos.trade_mode === 'EXCEPTIONAL_MOMENTUM_RUN' ? (
                              <Badge className="bg-purple-500/20 text-purple-300 border border-purple-500/40 text-[10px]">
                                MOMENTUM RUN
                              </Badge>
                            ) : (
                              <Badge variant="outline" className="text-[10px] text-muted-foreground">
                                NORMAL
                              </Badge>
                            )}
                          </td>
                          <td className="py-2 px-3 text-right text-amber-400 font-semibold">
                            {pos.trailing_stop_price ? `₹${pos.trailing_stop_price.toFixed(2)}` : '—'}
                          </td>
                          <td className="py-2 px-3 text-center">
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                // Find simulated position item to pass to close modal
                                const matchedPos = positions.find((p) => p.position_id === pos.position_id)
                                if (matchedPos) {
                                  setCloseModalPosition(matchedPos)
                                }
                              }}
                              className="h-6 px-2 text-[11px] text-rose-400 hover:text-rose-300"
                            >
                              Close
                            </Button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: STRATEGIES & SIGNALS */}
      {activeTab === 'strategies_signals' && (
        <div className="space-y-6">
          {/* Active Strategy Signals Header & Trigger */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Activity className="h-4 w-4 text-primary" />
                Active Strategy Signals
                <Badge variant="neutral" className="font-mono text-xs">
                  {signals.length}
                </Badge>
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Signals emitted by algorithmic strategy engines with target, stop-loss, and conviction scores
              </p>
            </div>

            <Button
              size="sm"
              onClick={handleEvaluateSignals}
              disabled={actionLoading === 'evaluate_signals'}
              className="text-xs font-semibold bg-primary hover:bg-primary/90 text-primary-foreground flex items-center gap-1.5"
            >
              {actionLoading === 'evaluate_signals' ? (
                <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              Evaluate Signals Now
            </Button>
          </div>

          {/* Signals Table */}
          {signals.length === 0 ? (
            <Card className="p-8 text-center bg-card/40 border-border/40">
              <Activity className="h-8 w-8 text-muted-foreground/40 mx-auto mb-2" />
              <p className="text-sm font-medium text-muted-foreground">No active strategy signals</p>
              <p className="text-xs text-muted-foreground/70 mt-1">
                Click "Evaluate Signals Now" above to trigger signal calculation across registered strategies.
              </p>
            </Card>
          ) : (
            <div className="overflow-x-auto border border-border/40 rounded-lg">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 font-mono text-muted-foreground border-b border-border/40">
                  <tr>
                    <th className="py-2 px-3">Signal ID</th>
                    <th className="py-2 px-3">Strategy</th>
                    <th className="py-2 px-3">Symbol</th>
                    <th className="py-2 px-3">Side</th>
                    <th className="py-2 px-3">Conviction</th>
                    <th className="py-2 px-3 text-right">Entry</th>
                    <th className="py-2 px-3 text-right">Stop Loss</th>
                    <th className="py-2 px-3 text-right">Target</th>
                    <th className="py-2 px-3 text-right">R:R</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 px-3 text-center">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/20 font-mono">
                  {signals.map((sig) => (
                    <tr key={sig.signal_id} className="hover:bg-muted/20">
                      <td className="py-2.5 px-3 font-semibold text-foreground">{sig.signal_id}</td>
                      <td className="py-2.5 px-3 text-muted-foreground">{sig.strategy_id}</td>
                      <td className="py-2.5 px-3 font-semibold">{sig.symbol}</td>
                      <td className="py-2.5 px-3">
                        <Badge
                          className={`text-[10px] px-1.5 py-0 font-semibold ${
                            sig.direction === 'BUY'
                              ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                              : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                          }`}
                        >
                          {sig.direction}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-1.5">
                          <div className="w-16 bg-muted rounded-full h-1.5 overflow-hidden">
                            <div
                              className="bg-primary h-full rounded-full"
                              style={{ width: `${Math.min(100, sig.conviction_score * 100)}%` }}
                            />
                          </div>
                          <span className="text-[11px] font-semibold">
                            {(sig.conviction_score * 100).toFixed(0)}%
                          </span>
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-right">₹{sig.suggested_entry_price.toFixed(2)}</td>
                      <td className="py-2.5 px-3 text-right text-rose-400">₹{sig.stop_loss_price.toFixed(2)}</td>
                      <td className="py-2.5 px-3 text-right text-emerald-400">₹{sig.target_price.toFixed(2)}</td>
                      <td className="py-2.5 px-3 text-right font-semibold">
                        1:{sig.reward_to_risk_ratio.toFixed(1)}
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge
                          className={`text-[10px] px-1.5 py-0 ${
                            sig.status === 'PENDING'
                              ? 'bg-blue-500/20 text-blue-400'
                              : sig.status === 'EXECUTED'
                              ? 'bg-emerald-500/20 text-emerald-400'
                              : 'bg-muted text-muted-foreground'
                          }`}
                        >
                          {sig.status}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        {sig.status === 'PENDING' && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleInvalidateSignal(sig.signal_id)}
                            className="h-6 px-2 text-[11px] text-rose-400 hover:text-rose-300"
                          >
                            Invalidate
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Registered Strategy Templates */}
          <div className="space-y-3 pt-4 border-t border-border/40">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Sliders className="h-4 w-4 text-primary" />
              Configured Strategies ({strategies.length})
            </h2>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {strategies.map((strat) => (
                <Card key={strat.strategy_id} className="p-4 bg-card/50 border-border/40 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-mono text-xs font-bold text-primary">{strat.strategy_id}</span>
                      <Badge
                        className={`text-[10px] px-1.5 py-0 ${
                          strat.is_active
                            ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                            : 'bg-muted text-muted-foreground'
                        }`}
                      >
                        {strat.is_active ? 'ACTIVE' : 'INACTIVE'}
                      </Badge>
                    </div>
                    <h3 className="text-sm font-semibold text-foreground mb-1">{strat.name}</h3>
                    <p className="text-xs text-muted-foreground line-clamp-2 mb-3">
                      {strat.description || 'Automated rule-based intraday strategy configuration.'}
                    </p>

                    <div className="space-y-1 text-[11px] font-mono text-muted-foreground mb-3">
                      <div>Timeframe: <span className="text-foreground">{strat.timeframe}</span></div>
                      <div>Segment: <span className="text-foreground">{strat.market_segment}</span></div>
                      <div>Version: <span className="text-foreground">v{strat.active_version}</span></div>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {strat.applicable_instruments.map((inst) => (
                          <span key={inst} className="px-1.5 py-0.2 bg-muted/60 rounded text-[10px] text-foreground">
                            {inst}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  <Button
                    variant="outline"
                    size="sm"
                    disabled={loadingPerf}
                    onClick={() => handleViewPerformance(strat.strategy_id)}
                    className="w-full text-xs font-mono mt-2"
                  >
                    {loadingPerf ? 'Loading...' : 'View Performance Telemetry'}
                  </Button>
                </Card>
              ))}
            </div>
          </div>

          {/* Strategy Performance Drawer/Card if loaded */}
          {selectedStrategyPerf && (
            <Card className="p-5 border-primary/40 bg-card/80 space-y-4">
              <div className="flex items-center justify-between border-b border-border/40 pb-3">
                <div>
                  <h3 className="text-sm font-bold flex items-center gap-2">
                    <Activity className="h-4 w-4 text-primary" />
                    Strategy Performance: {selectedStrategyPerf.strategy_id}
                  </h3>
                  <span className="text-xs text-muted-foreground font-mono">
                    Telemetry as of {selectedStrategyPerf.as_of_date}
                  </span>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedStrategyPerf(null)}
                  className="h-7 text-xs"
                >
                  Close
                </Button>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
                <div className="p-3 bg-muted/30 rounded border border-border/30">
                  <span className="text-[10px] text-muted-foreground uppercase font-mono block">Total Trades</span>
                  <span className="text-base font-mono font-bold">{selectedStrategyPerf.total_trades}</span>
                </div>
                <div className="p-3 bg-muted/30 rounded border border-border/30">
                  <span className="text-[10px] text-muted-foreground uppercase font-mono block">Win Rate</span>
                  <span className="text-base font-mono font-bold text-emerald-400">
                    {(selectedStrategyPerf.win_rate * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="p-3 bg-muted/30 rounded border border-border/30">
                  <span className="text-[10px] text-muted-foreground uppercase font-mono block">Profit Factor</span>
                  <span className="text-base font-mono font-bold text-foreground">
                    {selectedStrategyPerf.profit_factor.toFixed(2)}
                  </span>
                </div>
                <div className="p-3 bg-muted/30 rounded border border-border/30">
                  <span className="text-[10px] text-muted-foreground uppercase font-mono block">Net P&L</span>
                  <span
                    className={`text-base font-mono font-bold ${
                      selectedStrategyPerf.net_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                    }`}
                  >
                    ₹{selectedStrategyPerf.net_pnl.toFixed(2)}
                  </span>
                </div>
                <div className="p-3 bg-muted/30 rounded border border-border/30">
                  <span className="text-[10px] text-muted-foreground uppercase font-mono block">Total Costs</span>
                  <span className="text-base font-mono font-bold text-muted-foreground">
                    ₹{selectedStrategyPerf.total_costs.toFixed(2)}
                  </span>
                </div>
                <div className="p-3 bg-muted/30 rounded border border-border/30">
                  <span className="text-[10px] text-muted-foreground uppercase font-mono block">Max Drawdown</span>
                  <span className="text-base font-mono font-bold text-rose-400">
                    {(selectedStrategyPerf.max_drawdown_pct * 100).toFixed(1)}%
                  </span>
                </div>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* TAB 3: TRADING JOURNAL & PERFORMANCE */}
      {activeTab === 'journal' && (
        <div className="space-y-6">
          {/* Aggregate Metrics Bar */}
          {journalSummary && (
            <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-3">
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Total Logged</span>
                <span className="text-base font-mono font-bold">{journalSummary.total_trades}</span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Open Entries</span>
                <span className="text-base font-mono font-bold text-blue-400">{journalSummary.open_positions}</span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Closed</span>
                <span className="text-base font-mono font-bold">{journalSummary.closed_trades}</span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Win Rate</span>
                <span className="text-base font-mono font-bold text-emerald-400">
                  {journalSummary.win_rate_pct.toFixed(1)}%
                </span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Realized P&L</span>
                <span
                  className={`text-base font-mono font-bold ${
                    journalSummary.total_realized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  ₹{journalSummary.total_realized_pnl.toFixed(2)}
                </span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Profit Factor</span>
                <span className="text-base font-mono font-bold">{journalSummary.profit_factor.toFixed(2)}</span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Best Trade</span>
                <span className="text-base font-mono font-bold text-emerald-400">
                  +₹{journalSummary.best_trade_pnl.toFixed(2)}
                </span>
              </Card>
              <Card className="p-3 bg-card/60 border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase font-mono block">Worst Trade</span>
                <span className="text-base font-mono font-bold text-rose-400">
                  ₹{journalSummary.worst_trade_pnl.toFixed(2)}
                </span>
              </Card>
            </div>
          )}

          {/* Journal Entries Header */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-primary" />
                Hypothetical Trading Journal
                <Badge variant="neutral" className="font-mono text-xs">
                  {journalEntries.length}
                </Badge>
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Technical setup notes, execution discipline, lessons learned, and performance audit logs
              </p>
            </div>

            <Button
              size="sm"
              onClick={() => {
                setEditingJournalEntry(null)
                setJournalForm({
                  symbol: 'NIFTY 50',
                  direction: 'LONG',
                  proposed_entry_price: '',
                  stop_loss_price: '',
                  target_price: '',
                  quantity: '25',
                  technical_setup_notes: '',
                  lessons_learned: '',
                  tags: 'BREAKOUT, INTRADAY',
                })
                setShowJournalModal(true)
              }}
              className="text-xs font-semibold bg-primary hover:bg-primary/90 text-primary-foreground flex items-center gap-1.5"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Journal Entry
            </Button>
          </div>

          {/* Journal Table */}
          {journalEntries.length === 0 ? (
            <Card className="p-8 text-center bg-card/40 border-border/40">
              <BookOpen className="h-8 w-8 text-muted-foreground/40 mx-auto mb-2" />
              <p className="text-sm font-medium text-muted-foreground">No trading journal entries recorded</p>
              <p className="text-xs text-muted-foreground/70 mt-1">
                Record trade setup rationale and lessons learned by clicking "Add Journal Entry" above.
              </p>
            </Card>
          ) : (
            <div className="overflow-x-auto border border-border/40 rounded-lg">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/40 font-mono text-muted-foreground border-b border-border/40">
                  <tr>
                    <th className="py-2 px-3">Entry ID</th>
                    <th className="py-2 px-3">Date</th>
                    <th className="py-2 px-3">Symbol</th>
                    <th className="py-2 px-3">Direction</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 px-3 text-right">Entry (₹)</th>
                    <th className="py-2 px-3 text-right">SL (₹)</th>
                    <th className="py-2 px-3 text-right">Target (₹)</th>
                    <th className="py-2 px-3 text-right">Realized P&L</th>
                    <th className="py-2 px-3">Setup Notes</th>
                    <th className="py-2 px-3">Lessons Learned</th>
                    <th className="py-2 px-3 text-center">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/20 font-mono">
                  {journalEntries.map((ent) => (
                    <tr key={ent.entry_id} className="hover:bg-muted/20">
                      <td className="py-2.5 px-3 font-semibold text-foreground">{ent.entry_id}</td>
                      <td className="py-2.5 px-3 text-muted-foreground">{ent.session_date}</td>
                      <td className="py-2.5 px-3 font-semibold">{ent.symbol}</td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`font-semibold ${
                            ent.direction === 'LONG' || ent.direction === 'BUY'
                              ? 'text-emerald-400'
                              : 'text-rose-400'
                          }`}
                        >
                          {ent.direction}
                        </span>
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge
                          className={`text-[10px] px-1.5 py-0 ${
                            ent.status === 'CLOSED'
                              ? 'bg-muted text-muted-foreground'
                              : 'bg-emerald-500/20 text-emerald-400'
                          }`}
                        >
                          {ent.status}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        ₹{(ent.executed_entry_price || ent.proposed_entry_price).toFixed(2)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-rose-400">₹{ent.stop_loss_price.toFixed(2)}</td>
                      <td className="py-2.5 px-3 text-right text-emerald-400">₹{ent.target_price.toFixed(2)}</td>
                      <td className="py-2.5 px-3 text-right font-bold">
                        {ent.realized_pnl !== null && ent.realized_pnl !== undefined ? (
                          <span className={ent.realized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                            {ent.realized_pnl >= 0 ? '+' : ''}₹{ent.realized_pnl.toFixed(2)}
                          </span>
                        ) : (
                          <span className="text-muted-foreground font-normal">OPEN</span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground max-w-xs truncate font-sans">
                        {ent.technical_setup_notes || '—'}
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground max-w-xs truncate font-sans">
                        {ent.lessons_learned || '—'}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => openEditJournalModal(ent)}
                          className="h-6 px-2 text-[11px] text-primary"
                        >
                          <Edit2 className="h-3 w-3" />
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Historical Closed Paper Trades */}
          <div className="space-y-3 pt-4 border-t border-border/40">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <FileText className="h-4 w-4 text-emerald-400" />
              Closed Paper Trades History ({trades.length})
            </h2>

            {trades.length === 0 ? (
              <Card className="p-6 text-center bg-card/40 border-border/40">
                <p className="text-xs text-muted-foreground">No historical closed paper trades found</p>
              </Card>
            ) : (
              <div className="overflow-x-auto border border-border/40 rounded-lg max-h-80">
                <table className="w-full text-xs text-left">
                  <thead className="bg-muted/40 font-mono text-muted-foreground border-b border-border/40 sticky top-0">
                    <tr>
                      <th className="py-2 px-3">Trade ID</th>
                      <th className="py-2 px-3">Symbol</th>
                      <th className="py-2 px-3">Direction</th>
                      <th className="py-2 px-3 text-right">Qty</th>
                      <th className="py-2 px-3 text-right">Entry</th>
                      <th className="py-2 px-3 text-right">Exit</th>
                      <th className="py-2 px-3 text-right">Gross P&L</th>
                      <th className="py-2 px-3 text-right">NSE Costs</th>
                      <th className="py-2 px-3 text-right">Net P&L</th>
                      <th className="py-2 px-3 text-right">Return %</th>
                      <th className="py-2 px-3">Exit Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/20 font-mono">
                    {trades.map((tr) => (
                      <tr key={tr.trade_id} className="hover:bg-muted/20">
                        <td className="py-2 px-3 font-semibold text-foreground">{tr.trade_id}</td>
                        <td className="py-2 px-3 font-semibold">{tr.symbol}</td>
                        <td className="py-2 px-3">
                          <span
                            className={
                              tr.direction === 'BUY' ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'
                            }
                          >
                            {tr.direction}
                          </span>
                        </td>
                        <td className="py-2 px-3 text-right">{tr.quantity}</td>
                        <td className="py-2 px-3 text-right">₹{tr.entry_price.toFixed(2)}</td>
                        <td className="py-2 px-3 text-right">₹{tr.exit_price.toFixed(2)}</td>
                        <td
                          className={`py-2 px-3 text-right ${
                            tr.gross_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          ₹{tr.gross_pnl.toFixed(2)}
                        </td>
                        <td className="py-2 px-3 text-right text-muted-foreground">₹{tr.total_costs.toFixed(2)}</td>
                        <td
                          className={`py-2 px-3 text-right font-bold ${
                            tr.net_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {tr.net_pnl >= 0 ? '+' : ''}₹{tr.net_pnl.toFixed(2)}
                        </td>
                        <td
                          className={`py-2 px-3 text-right ${
                            tr.return_pct >= 0 ? 'text-emerald-400 font-semibold' : 'text-rose-400 font-semibold'
                          }`}
                        >
                          {(tr.return_pct * 100).toFixed(2)}%
                        </td>
                        <td className="py-2 px-3 text-muted-foreground text-[11px]">{tr.exit_reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: COST MODEL & EXECUTION TRANSPARENCY */}
      {activeTab === 'cost_model' && (
        <div className="space-y-6">
          <Card className="p-6 border-border/40 bg-card/60 space-y-4">
            <div className="flex items-center gap-2">
              <Calculator className="h-5 w-5 text-primary" />
              <h2 className="text-base font-semibold">ESTIMATED_NSE_v2 Statutory Cost Model</h2>
            </div>
            <p className="text-sm text-muted-foreground">
              All simulated paper trading fills automatically model statutory Indian exchange transaction charges to ensure paper performance is realistic and avoid the zero-friction illusion.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 pt-2">
              <div className="p-4 bg-muted/20 border border-border/30 rounded-lg space-y-1.5">
                <span className="text-xs font-mono font-bold text-primary">Brokerage</span>
                <p className="text-xs text-muted-foreground">
                  Flat ₹20 per executed order (or 0.03% whichever is lower). Applied on both entry and exit.
                </p>
              </div>

              <div className="p-4 bg-muted/20 border border-border/30 rounded-lg space-y-1.5">
                <span className="text-xs font-mono font-bold text-primary">Securities Transaction Tax (STT)</span>
                <p className="text-xs text-muted-foreground">
                  0.0125% on the sell side for intraday equity trades; 0.1% on both buy & sell for delivery trades.
                </p>
              </div>

              <div className="p-4 bg-muted/20 border border-border/30 rounded-lg space-y-1.5">
                <span className="text-xs font-mono font-bold text-primary">Exchange Turnover Charges</span>
                <p className="text-xs text-muted-foreground">
                  NSE: 0.00345% of total trade turnover value on both buy and sell legs.
                </p>
              </div>

              <div className="p-4 bg-muted/20 border border-border/30 rounded-lg space-y-1.5">
                <span className="text-xs font-mono font-bold text-primary">GST (Goods & Services Tax)</span>
                <p className="text-xs text-muted-foreground">
                  18% statutory tax applied on (Brokerage + Exchange turnover charges).
                </p>
              </div>

              <div className="p-4 bg-muted/20 border border-border/30 rounded-lg space-y-1.5">
                <span className="text-xs font-mono font-bold text-primary">SEBI Turnover Charges</span>
                <p className="text-xs text-muted-foreground">
                  ₹10 per crore of total turnover across all market segments.
                </p>
              </div>

              <div className="p-4 bg-muted/20 border border-border/30 rounded-lg space-y-1.5">
                <span className="text-xs font-mono font-bold text-primary">Dynamic Market Impact Slippage</span>
                <p className="text-xs text-muted-foreground">
                  2 to 5 bps estimated bid-ask spread crossing friction depending on order quantity and liquidity.
                </p>
              </div>
            </div>
          </Card>

          {/* Pre-Trade Risk Gates Overview */}
          <Card className="p-6 border-border/40 bg-card/60 space-y-4">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-5 w-5 text-amber-400" />
              <h2 className="text-base font-semibold">12 Pre-Trade Risk Guardrail Checks</h2>
            </div>
            <p className="text-sm text-muted-foreground">
              Every simulated order is evaluated synchronously against these hard gates before any fill is generated.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 text-xs font-mono">
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>1. Safety Kill-Switch State</span>
                <Badge variant="outline" className="text-emerald-400 border-emerald-500/30">DISARMED</Badge>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>2. Max Single Order Exposure</span>
                <span className="text-muted-foreground">₹1,50,000 Cap</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>3. Max Open Portfolio Exposure</span>
                <span className="text-muted-foreground">₹3,50,000 Cap</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>4. Daily Loss Limit Gate</span>
                <span className="text-muted-foreground">3.00% Drawdown Halt</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>5. Max Consecutive Losses</span>
                <span className="text-muted-foreground">3 Losses Auto-Pause</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>6. Exchange Freeze Quantity Check</span>
                <span className="text-muted-foreground">Auto-Split Over Freeze</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>7. Market Operating Hours Gate</span>
                <span className="text-muted-foreground">09:15 to 15:30 IST</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>8. Mandatory Square-Off Cutoff</span>
                <span className="text-muted-foreground">15:15 IST Enforced</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>9. Max Open Positions Gate</span>
                <span className="text-muted-foreground">5 Positions Max</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>10. Minimum Reward-to-Risk Gate</span>
                <span className="text-muted-foreground">1:1.5 Threshold</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>11. Instrument Liquidity & Master Gate</span>
                <span className="text-muted-foreground">Active Universe Only</span>
              </div>
              <div className="p-3 bg-muted/30 border border-border/30 rounded flex items-center justify-between">
                <span>12. Max Position Capital Allocation</span>
                <span className="text-muted-foreground">25% Capital Cap</span>
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* Close Position Modal */}
      {closeModalPosition && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <Card className="w-full max-w-md p-6 bg-card border-border/60 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-border/40 pb-3">
              <h3 className="text-base font-bold text-foreground">
                Close Simulated Position: {closeModalPosition.symbol}
              </h3>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setCloseModalPosition(null)}
                className="h-6 w-6 p-0"
              >
                ✕
              </Button>
            </div>

            <div className="space-y-3 text-xs">
              <div className="p-3 bg-muted/30 rounded border border-border/30 grid grid-cols-2 gap-2 font-mono">
                <div>Direction: <span className="font-bold">{closeModalPosition.direction}</span></div>
                <div>Open Qty: <span className="font-bold">{closeModalPosition.quantity}</span></div>
                <div>Avg Entry: ₹{closeModalPosition.average_entry_price.toFixed(2)}</div>
                <div>CMP: ₹{closeModalPosition.current_market_price.toFixed(2)}</div>
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">
                  Exit Quantity (Leave blank for full close: {closeModalPosition.quantity})
                </label>
                <input
                  type="number"
                  placeholder={closeModalPosition.quantity.toString()}
                  value={closeQty}
                  onChange={(e) => setCloseQty(e.target.value)}
                  className="w-full bg-background border border-border/60 rounded px-3 py-1.5 text-xs font-mono"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Exit Reason</label>
                <select
                  value={closeReason}
                  onChange={(e) => setCloseReason(e.target.value)}
                  className="w-full bg-background border border-border/60 rounded px-3 py-1.5 text-xs font-mono"
                >
                  <option value="MANUAL">MANUAL (Operator Discretionary)</option>
                  <option value="TARGET">TARGET REACHED</option>
                  <option value="STOP_LOSS">STOP LOSS HIT</option>
                  <option value="SESSION_SQUARE_OFF">SESSION SQUARE-OFF</option>
                </select>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-border/40">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCloseModalPosition(null)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                size="sm"
                onClick={handleClosePosition}
                disabled={actionLoading === 'close_position'}
                className="text-xs font-semibold bg-rose-600 hover:bg-rose-700"
              >
                {actionLoading === 'close_position' ? 'Closing...' : 'Confirm Close Position'}
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* Emergency Square-Off Confirmation Modal */}
      {showSquareOffModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <Card className="w-full max-w-md p-6 bg-card border-rose-500/50 shadow-xl space-y-4">
            <div className="flex items-center gap-2 text-rose-400">
              <AlertTriangle className="h-5 w-5" />
              <h3 className="text-base font-bold">Confirm Emergency Square-Off</h3>
            </div>

            <p className="text-xs text-muted-foreground">
              Are you sure you want to forcibly close all <strong>{positions.length}</strong> active open paper positions at current market prices? This action will generate closing fills and reset daily usage.
            </p>

            <div className="flex justify-end gap-2 pt-2 border-t border-border/40">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowSquareOffModal(false)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                variant="destructive"
                size="sm"
                onClick={handleSquareOffAll}
                disabled={actionLoading === 'square_off'}
                className="text-xs font-semibold bg-rose-600 hover:bg-rose-700"
              >
                {actionLoading === 'square_off' ? 'Closing...' : 'Yes, Square-Off All'}
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* Trading Journal Modal */}
      {showJournalModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <Card className="w-full max-w-lg p-6 bg-card border-border/60 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-border/40 pb-3">
              <h3 className="text-base font-bold">
                {editingJournalEntry ? `Edit Journal Entry: ${editingJournalEntry.entry_id}` : 'Record Trading Journal Entry'}
              </h3>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowJournalModal(false)}
                className="h-6 w-6 p-0"
              >
                ✕
              </Button>
            </div>

            <form onSubmit={handleSaveJournalEntry} className="space-y-3 text-xs">
              {!editingJournalEntry && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs font-medium text-muted-foreground block mb-1">Symbol</label>
                      <input
                        type="text"
                        required
                        value={journalForm.symbol}
                        onChange={(e) => setJournalForm({ ...journalForm, symbol: e.target.value })}
                        className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 font-mono"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-muted-foreground block mb-1">Direction</label>
                      <select
                        value={journalForm.direction}
                        onChange={(e) => setJournalForm({ ...journalForm, direction: e.target.value })}
                        className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 font-mono"
                      >
                        <option value="LONG">LONG</option>
                        <option value="SHORT">SHORT</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-3">
                    <div>
                      <label className="text-xs font-medium text-muted-foreground block mb-1">Entry Price (₹)</label>
                      <input
                        type="number"
                        step="0.05"
                        required
                        value={journalForm.proposed_entry_price}
                        onChange={(e) => setJournalForm({ ...journalForm, proposed_entry_price: e.target.value })}
                        className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 font-mono"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-muted-foreground block mb-1">Stop Loss (₹)</label>
                      <input
                        type="number"
                        step="0.05"
                        required
                        value={journalForm.stop_loss_price}
                        onChange={(e) => setJournalForm({ ...journalForm, stop_loss_price: e.target.value })}
                        className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 font-mono"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-medium text-muted-foreground block mb-1">Target (₹)</label>
                      <input
                        type="number"
                        step="0.05"
                        required
                        value={journalForm.target_price}
                        onChange={(e) => setJournalForm({ ...journalForm, target_price: e.target.value })}
                        className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 font-mono"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Technical Setup Notes</label>
                <textarea
                  rows={2}
                  disabled={!!editingJournalEntry}
                  placeholder="Rationale: Breakout above morning VWAP with RSI bullish divergence..."
                  value={journalForm.technical_setup_notes}
                  onChange={(e) => setJournalForm({ ...journalForm, technical_setup_notes: e.target.value })}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-sans disabled:opacity-60"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Lessons Learned / Post-Mortem</label>
                <textarea
                  rows={2}
                  placeholder="Followed plan precisely, or exited early due to emotional impatience..."
                  value={journalForm.lessons_learned}
                  onChange={(e) => setJournalForm({ ...journalForm, lessons_learned: e.target.value })}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 text-xs font-sans"
                />
              </div>

              <div>
                <label className="text-xs font-medium text-muted-foreground block mb-1">Tags (comma-separated)</label>
                <input
                  type="text"
                  placeholder="BREAKOUT, VWAP, INTRADAY"
                  value={journalForm.tags}
                  onChange={(e) => setJournalForm({ ...journalForm, tags: e.target.value })}
                  className="w-full bg-background border border-border/60 rounded px-2.5 py-1.5 font-mono"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-border/40">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowJournalModal(false)}
                  className="text-xs"
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={actionLoading === 'save_journal'}
                  className="text-xs font-semibold bg-primary hover:bg-primary/90 text-primary-foreground"
                >
                  {actionLoading === 'save_journal' ? 'Saving...' : 'Save Entry'}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  )
}
