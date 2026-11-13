import React, { useState, useEffect, useCallback, useMemo } from 'react'
import {
  TrendingUp,
  TrendingDown,
  RefreshCw,
  Compass,
  BarChart2,
  Layers,
  ShieldAlert,
  ChevronRight,
  Sliders,
  CheckCircle2,
  Clock,
  Target,
  Hash,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { CandlestickChart, type ChartOverlayLine } from '@/components/charts/CandlestickChart'
import type { CandleItem, CandlesResponse } from '@/types/marketData'
import type {
  IndicatorsQueryResponse,
  PivotsData,
  SupportResistanceResponse,
  CandlePatternsResponse,
  MarketStructureOverview,
  IndicatorPoint,
} from '@/types/analytics'

const PRESET_INSTRUMENTS = [
  { key: 'NSE_INDEX|Nifty 50', symbol: 'NIFTY 50' },
  { key: 'NSE_INDEX|Nifty Bank', symbol: 'BANK NIFTY' },
  { key: 'NSE_EQ|INE002A01018', symbol: 'RELIANCE' },
  { key: 'NSE_EQ|INE467B01029', symbol: 'TCS' },
  { key: 'NSE_EQ|INE040A01034', symbol: 'HDFCBANK' },
  { key: 'NSE_EQ|INE009A01021', symbol: 'INFY' },
]

const TIMEFRAMES = [
  { label: '1m', value: '1m' },
  { label: '5m', value: '5m' },
  { label: '15m', value: '15m' },
  { label: '30m', value: '30m' },
  { label: '1h', value: '1h' },
  { label: '1d', value: '1d' },
]

type ActiveTab = 'chart' | 'pivots' | 'patterns'

export const TechnicalAnalysis: React.FC = () => {
  // Navigation & View state
  const [activeTab, setActiveTab] = useState<ActiveTab>('chart')
  const [selectedInstrument, setSelectedInstrument] = useState<string>('NSE_INDEX|Nifty 50')
  const [timeframe, setTimeframe] = useState<string>('5m')

  // Overlay toggles
  const [showEMA9, setShowEMA9] = useState<boolean>(true)
  const [showEMA20, setShowEMA20] = useState<boolean>(true)
  const [showEMA50, setShowEMA50] = useState<boolean>(true)
  const [showEMA200, setShowEMA200] = useState<boolean>(false)
  const [showSMA20, setShowSMA20] = useState<boolean>(false)
  const [showBollinger, setShowBollinger] = useState<boolean>(false)
  const [showSupertrend, setShowSupertrend] = useState<boolean>(true)
  const [showVWAP, setShowVWAP] = useState<boolean>(false)

  // Sub-indicator views
  const [activeSubPanel, setActiveSubPanel] = useState<'rsi' | 'macd' | 'none'>('rsi')

  // Data states
  const [candles, setCandles] = useState<CandleItem[]>([])
  const [indicatorsData, setIndicatorsData] = useState<IndicatorsQueryResponse | null>(null)
  const [pivotsData, setPivotsData] = useState<PivotsData | null>(null)
  const [supportResistance, setSupportResistance] = useState<SupportResistanceResponse | null>(null)
  const [candlePatterns, setCandlePatterns] = useState<CandlePatternsResponse | null>(null)
  const [marketStructure, setMarketStructure] = useState<MarketStructureOverview | null>(null)

  // State
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  // 1. Fetch candles
  const fetchCandles = useCallback(async (key: string, tf: string) => {
    try {
      const resp = await apiClient.get<CandlesResponse>('/market/candles', {
        params: { instrument_key: key, timeframe: tf, page: 1, page_size: 250 },
      })
      if (resp.data && Array.isArray(resp.data.candles)) {
        setCandles(resp.data.candles)
      }
    } catch (err) {
      console.error('Failed to load candles for technical analysis:', err)
    }
  }, [])

  // 2. Fetch technical indicators series
  const fetchIndicators = useCallback(async (key: string, tf: string) => {
    try {
      const resp = await apiClient.get<IndicatorsQueryResponse>('/analytics/indicators', {
        params: { instrument_key: key, timeframe: tf, limit: 250 },
      })
      setIndicatorsData(resp.data)
    } catch (err) {
      console.error('Failed to load indicators:', err)
    }
  }, [])

  // 3. Fetch pivots
  const fetchPivots = useCallback(async (key: string) => {
    try {
      const resp = await apiClient.get<PivotsData>('/analytics/pivots', {
        params: { instrument_key: key },
      })
      setPivotsData(resp.data)
    } catch (err) {
      console.error('Failed to load pivots:', err)
    }
  }, [])

  // 4. Fetch Support & Resistance
  const fetchSupportResistance = useCallback(async (key: string, tf: string) => {
    try {
      const resp = await apiClient.get<SupportResistanceResponse>('/analytics/support-resistance', {
        params: { instrument_key: key, timeframe: tf, window: 2 },
      })
      setSupportResistance(resp.data)
    } catch (err) {
      console.error('Failed to load S/R:', err)
    }
  }, [])

  // 5. Fetch Candlestick Patterns
  const fetchCandlePatterns = useCallback(async (key: string, tf: string) => {
    try {
      const resp = await apiClient.get<CandlePatternsResponse>('/analytics/candle-patterns', {
        params: { instrument_key: key, timeframe: tf, limit: 150 },
      })
      setCandlePatterns(resp.data)
    } catch (err) {
      console.error('Failed to load candle patterns:', err)
    }
  }, [])

  // 6. Fetch Market Structure & Regime
  const fetchMarketStructure = useCallback(async (key: string, tf: string) => {
    try {
      const resp = await apiClient.get<MarketStructureOverview>('/analytics/market-structure', {
        params: { instrument_key: key, timeframe: tf },
      })
      setMarketStructure(resp.data)
    } catch (err) {
      console.error('Failed to load market structure:', err)
    }
  }, [])

  // Master loader
  const loadAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      await Promise.all([
        fetchCandles(selectedInstrument, timeframe),
        fetchIndicators(selectedInstrument, timeframe),
        fetchPivots(selectedInstrument),
        fetchSupportResistance(selectedInstrument, timeframe),
        fetchCandlePatterns(selectedInstrument, timeframe),
        fetchMarketStructure(selectedInstrument, timeframe),
      ])
    } catch (err: unknown) {
      console.error('Error loading technical analysis suite:', err)
      setError('Encountered an issue loading technical indicator calculations.')
    } finally {
      setLoading(false)
    }
  }, [
    selectedInstrument,
    timeframe,
    fetchCandles,
    fetchIndicators,
    fetchPivots,
    fetchSupportResistance,
    fetchCandlePatterns,
    fetchMarketStructure,
  ])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  // Prepare chart overlay lines from indicatorsData series
  const chartOverlays: ChartOverlayLine[] = useMemo(() => {
    if (!indicatorsData || !indicatorsData.series || indicatorsData.series.length === 0) {
      return []
    }

    const series = indicatorsData.series
    const overlays: ChartOverlayLine[] = []

    // EMA 9
    overlays.push({
      id: 'ema9',
      name: 'EMA 9',
      color: '#06B6D4', // cyan
      lineWidth: 2,
      visible: showEMA9,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.ema_9 })),
    })

    // EMA 20
    overlays.push({
      id: 'ema20',
      name: 'EMA 20',
      color: '#F59E0B', // amber
      lineWidth: 2,
      visible: showEMA20,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.ema_20 })),
    })

    // EMA 50
    overlays.push({
      id: 'ema50',
      name: 'EMA 50',
      color: '#A855F7', // purple
      lineWidth: 2,
      visible: showEMA50,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.ema_50 })),
    })

    // EMA 200
    overlays.push({
      id: 'ema200',
      name: 'EMA 200',
      color: '#F43F5E', // rose
      lineWidth: 2,
      visible: showEMA200,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.ema_200 })),
    })

    // SMA 20
    overlays.push({
      id: 'sma20',
      name: 'SMA 20',
      color: '#3B82F6', // blue
      lineWidth: 1,
      visible: showSMA20,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.sma_20 })),
    })

    // Supertrend
    overlays.push({
      id: 'supertrend',
      name: 'Supertrend',
      color: '#10B981', // emerald
      lineWidth: 2,
      visible: showSupertrend,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.supertrend })),
    })

    // VWAP
    overlays.push({
      id: 'vwap',
      name: 'VWAP',
      color: '#FB923C', // orange
      lineWidth: 2,
      visible: showVWAP,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.vwap })),
    })

    // Bollinger Upper & Lower
    overlays.push({
      id: 'bbupper',
      name: 'BB Upper',
      color: '#38BDF8',
      lineWidth: 1,
      visible: showBollinger,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.bb_upper })),
    })
    overlays.push({
      id: 'bblower',
      name: 'BB Lower',
      color: '#38BDF8',
      lineWidth: 1,
      visible: showBollinger,
      data: series.map((p: IndicatorPoint) => ({ timestamp: p.timestamp, value: p.bb_lower })),
    })

    return overlays
  }, [
    indicatorsData,
    showEMA9,
    showEMA20,
    showEMA50,
    showEMA200,
    showSMA20,
    showSupertrend,
    showVWAP,
    showBollinger,
  ])

  // Latest calculated indicators
  const latestInd = indicatorsData?.latest_indicators

  // CPR Calculations derived from pivotsData
  const cprMetrics = useMemo(() => {
    if (!pivotsData || !pivotsData.pdh || !pivotsData.pdl || !pivotsData.pdc || !pivotsData.pivot) {
      return null
    }
    const { pdh, pdl, pivot } = pivotsData
    const bc = (pdh + pdl) / 2
    const tc = 2 * pivot - bc
    const width = Math.abs(tc - bc)
    const widthPct = (width / pivot) * 100
    const classification = widthPct < 0.25 ? 'Narrow (Trending)' : widthPct > 0.65 ? 'Wide (Rangebound)' : 'Average'

    return {
      pivot,
      bc,
      tc,
      width,
      widthPct,
      classification,
    }
  }, [pivotsData])

  return (
    <div className="space-y-6 max-w-[1720px] mx-auto pb-12">
      {/* 1. Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyan-400 uppercase tracking-wider mb-1">
            <Compass className="w-3.5 h-3.5" />
            <span>Module 05 / Technical Indicators & Structure</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-100 flex items-center space-x-3">
            <span>Technical Analysis & Market Structure</span>
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Deterministic technical formulas, CPR pivots, S/R swing clusters, and candlestick pattern recognition
          </p>
        </div>

        {/* Provenance & Refresh controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse" />
            DERIVED / SIMULATED DATA
          </span>
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-blue-500/10 border border-blue-500/20 text-blue-300 text-xs font-mono">
            BACKEND COMPUTATION ENGINE
          </span>
          <Button
            variant="outline"
            size="sm"
            onClick={loadAll}
            disabled={loading}
            className="text-xs h-8"
          >
            <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Error Alert (if any) */}
      {error && (
        <div className="bg-rose-950/20 border border-rose-900/40 rounded-lg p-3 text-xs text-rose-300 font-mono flex items-center justify-between">
          <span>{error}</span>
          <Button size="sm" variant="outline" onClick={loadAll} className="text-xs h-7">Retry</Button>
        </div>
      )}

      {/* 2. Symbol & Timeframe Selection Strip */}
      <div className="bg-[#0E131F] border border-slate-800 rounded-lg p-3.5 flex flex-wrap items-center justify-between gap-4 shadow-sm">
        {/* Symbol Selector */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-medium text-slate-400 mr-1 flex items-center">
            <BarChart2 className="w-3.5 h-3.5 mr-1 text-slate-500" />
            Asset:
          </span>
          {PRESET_INSTRUMENTS.map(item => (
            <button
              key={item.key}
              onClick={() => setSelectedInstrument(item.key)}
              className={`px-3 py-1.5 rounded text-xs font-medium transition-all ${
                selectedInstrument === item.key
                  ? 'bg-blue-600 text-white shadow-sm ring-1 ring-blue-400 font-semibold'
                  : 'bg-slate-900/80 text-slate-300 hover:bg-slate-800 hover:text-white border border-slate-800'
              }`}
            >
              {item.symbol}
            </button>
          ))}
        </div>

        {/* Timeframe Selector */}
        <div className="flex items-center space-x-1 bg-slate-900 p-0.5 rounded border border-slate-800">
          <span className="text-[11px] font-mono text-slate-500 px-2 flex items-center">
            <Clock className="w-3 h-3 mr-1" /> TF:
          </span>
          {TIMEFRAMES.map(tf => (
            <button
              key={tf.value}
              onClick={() => setTimeframe(tf.value)}
              className={`px-2.5 py-1 rounded text-xs font-mono font-medium transition-colors ${
                timeframe === tf.value
                  ? 'bg-blue-600 text-white font-semibold shadow-sm'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
              }`}
            >
              {tf.label}
            </button>
          ))}
        </div>
      </div>

      {/* 3. Hero Indicator Metrics Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {/* RSI (14) */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">RSI (14)</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-white">
              {latestInd?.rsi_14 !== undefined && latestInd?.rsi_14 !== null ? latestInd.rsi_14.toFixed(1) : '—'}
            </span>
            {latestInd?.rsi_14 !== undefined && latestInd?.rsi_14 !== null && (
              <span className={`text-[10px] font-mono px-1.5 py-0.2 rounded font-semibold ${
                latestInd.rsi_14 >= 70
                  ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                  : latestInd.rsi_14 <= 30
                  ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                  : 'bg-slate-800 text-slate-300'
              }`}>
                {latestInd.rsi_14 >= 70 ? 'OVERBOUGHT' : latestInd.rsi_14 <= 30 ? 'OVERSOLD' : 'NEUTRAL'}
              </span>
            )}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">Threshold: 70 / 30</div>
        </Card>

        {/* MACD Histogram */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">MACD (12, 26, 9)</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className={`text-xl font-bold font-mono ${
              (latestInd?.macd_hist ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'
            }`}>
              {latestInd?.macd_hist !== undefined && latestInd?.macd_hist !== null ? latestInd.macd_hist.toFixed(2) : '—'}
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              {(latestInd?.macd_hist ?? 0) >= 0 ? 'Bullish' : 'Bearish'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Line: {latestInd?.macd?.toFixed(1) ?? '—'} | Sig: {latestInd?.macd_signal?.toFixed(1) ?? '—'}
          </div>
        </Card>

        {/* Supertrend */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Supertrend (10, 3)</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-white">
              {latestInd?.supertrend !== undefined && latestInd?.supertrend !== null ? latestInd.supertrend.toFixed(1) : '—'}
            </span>
            <span className={`text-[10px] font-mono px-1.5 py-0.2 rounded font-semibold ${
              (latestInd?.supertrend_direction ?? 1) > 0
                ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                : 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
            }`}>
              {(latestInd?.supertrend_direction ?? 1) > 0 ? 'BULL (+1)' : 'BEAR (-1)'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">Stop / Trailing Pivot</div>
        </Card>

        {/* ATR (14) */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">ATR (14) Volatility</div>
          <div className="text-xl font-bold font-mono text-sky-400 mt-1">
            {latestInd?.atr_14 !== undefined && latestInd?.atr_14 !== null ? latestInd.atr_14.toFixed(2) : '—'}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Average True Range pts
          </div>
        </Card>

        {/* RVOL */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Relative Volume</div>
          <div className="text-xl font-bold font-mono text-purple-400 mt-1">
            {latestInd?.rvol !== undefined && latestInd?.rvol !== null ? `${latestInd.rvol.toFixed(2)}x` : '1.00x'}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            vs 20-period Vol SMA
          </div>
        </Card>

        {/* Trend Conviction */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Trend Regime</div>
          <div className="flex items-center space-x-1.5 mt-1">
            {marketStructure?.trend?.trend === 'BULLISH' ? (
              <TrendingUp className="w-4 h-4 text-emerald-400" />
            ) : marketStructure?.trend?.trend === 'BEARISH' ? (
              <TrendingDown className="w-4 h-4 text-rose-400" />
            ) : (
              <Sliders className="w-4 h-4 text-amber-400" />
            )}
            <span className={`text-base font-bold font-mono ${
              marketStructure?.trend?.trend === 'BULLISH'
                ? 'text-emerald-400'
                : marketStructure?.trend?.trend === 'BEARISH'
                ? 'text-rose-400'
                : 'text-amber-400'
            }`}>
              {marketStructure?.trend?.trend || 'SIDEWAYS'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Score: {marketStructure?.trend?.score ?? 0}/5 • Conviction: {Math.round((marketStructure?.trend?.conviction ?? 0) * 100)}%
          </div>
        </Card>
      </div>

      {/* 4. Tab Navigation Strip */}
      <div className="flex border-b border-slate-800 space-x-6 text-sm font-medium">
        <button
          onClick={() => setActiveTab('chart')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'chart'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <BarChart2 className="w-4 h-4" />
          <span>Technical Chart & Overlays</span>
        </button>

        <button
          onClick={() => setActiveTab('pivots')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'pivots'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Target className="w-4 h-4" />
          <span>Pivots & S/R Clusters</span>
        </button>

        <button
          onClick={() => setActiveTab('patterns')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'patterns'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Layers className="w-4 h-4" />
          <span>Patterns & Market Structure</span>
        </button>
      </div>

      {/* 5. TAB 1: Technical Chart & Indicator Overlays */}
      {activeTab === 'chart' && (
        <div className="space-y-4">
          {/* Overlay Controls Bar */}
          <div className="bg-[#0E131F] border border-slate-800 rounded-lg p-3 flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-slate-500 mr-1 flex items-center">
                <Sliders className="w-3.5 h-3.5 mr-1" />
                Overlays:
              </span>

              {/* EMA 9 */}
              <button
                onClick={() => setShowEMA9(!showEMA9)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showEMA9 ? 'bg-[#06B6D4]/15 border-[#06B6D4] text-[#06B6D4]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#06B6D4]" />
                <span>EMA 9</span>
              </button>

              {/* EMA 20 */}
              <button
                onClick={() => setShowEMA20(!showEMA20)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showEMA20 ? 'bg-[#F59E0B]/15 border-[#F59E0B] text-[#F59E0B]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#F59E0B]" />
                <span>EMA 20</span>
              </button>

              {/* EMA 50 */}
              <button
                onClick={() => setShowEMA50(!showEMA50)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showEMA50 ? 'bg-[#A855F7]/15 border-[#A855F7] text-[#A855F7]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#A855F7]" />
                <span>EMA 50</span>
              </button>

              {/* EMA 200 */}
              <button
                onClick={() => setShowEMA200(!showEMA200)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showEMA200 ? 'bg-[#F43F5E]/15 border-[#F43F5E] text-[#F43F5E]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#F43F5E]" />
                <span>EMA 200</span>
              </button>

              {/* SMA 20 */}
              <button
                onClick={() => setShowSMA20(!showSMA20)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showSMA20 ? 'bg-[#3B82F6]/15 border-[#3B82F6] text-[#3B82F6]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#3B82F6]" />
                <span>SMA 20</span>
              </button>

              {/* Supertrend */}
              <button
                onClick={() => setShowSupertrend(!showSupertrend)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showSupertrend ? 'bg-[#10B981]/15 border-[#10B981] text-[#10B981]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#10B981]" />
                <span>Supertrend</span>
              </button>

              {/* Bollinger Bands */}
              <button
                onClick={() => setShowBollinger(!showBollinger)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showBollinger ? 'bg-[#38BDF8]/15 border-[#38BDF8] text-[#38BDF8]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#38BDF8]" />
                <span>BBands (20,2)</span>
              </button>

              {/* VWAP */}
              <button
                onClick={() => setShowVWAP(!showVWAP)}
                className={`px-2 py-1 rounded border transition-colors flex items-center space-x-1 ${
                  showVWAP ? 'bg-[#FB923C]/15 border-[#FB923C] text-[#FB923C]' : 'bg-slate-900 border-slate-800 text-slate-500'
                }`}
              >
                <span className="w-2 h-2 rounded-full bg-[#FB923C]" />
                <span>VWAP</span>
              </button>
            </div>

            {/* Sub-panel selector */}
            <div className="flex items-center space-x-1.5 bg-slate-900 p-0.5 rounded border border-slate-800">
              <span className="text-[11px] text-slate-500 px-1">Sub-Panel:</span>
              <button
                onClick={() => setActiveSubPanel('rsi')}
                className={`px-2 py-0.5 rounded ${
                  activeSubPanel === 'rsi' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-400 hover:text-white'
                }`}
              >
                RSI (14)
              </button>
              <button
                onClick={() => setActiveSubPanel('macd')}
                className={`px-2 py-0.5 rounded ${
                  activeSubPanel === 'macd' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-400 hover:text-white'
                }`}
              >
                MACD
              </button>
              <button
                onClick={() => setActiveSubPanel('none')}
                className={`px-2 py-0.5 rounded ${
                  activeSubPanel === 'none' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-400 hover:text-white'
                }`}
              >
                Hide
              </button>
            </div>
          </div>

          {/* Main Chart with Overlays */}
          <CandlestickChart
            candles={candles}
            overlays={chartOverlays}
            height={440}
            showVolume={true}
            watermarkText="TECHNICAL INDICATORS ENGINE"
          />

          {/* Sub-Indicator Panel: RSI */}
          {activeSubPanel === 'rsi' && indicatorsData && indicatorsData.series.length > 0 && (
            <Card className="bg-[#0B0E14] border-slate-800 p-3">
              <div className="flex items-center justify-between text-xs font-mono text-slate-400 mb-2 px-1">
                <span className="font-semibold text-cyan-400">Relative Strength Index (RSI 14)</span>
                <div className="flex items-center space-x-3 text-[11px]">
                  <span className="text-rose-400">Overbought: 70</span>
                  <span className="text-slate-500">Mid: 50</span>
                  <span className="text-emerald-400">Oversold: 30</span>
                  <span className="text-slate-200">Current: <strong>{latestInd?.rsi_14?.toFixed(1) ?? '—'}</strong></span>
                </div>
              </div>

              {/* Crisp SVG Sparkline for RSI */}
              <div className="w-full h-24 bg-[#0E131F] rounded border border-slate-800 relative overflow-hidden">
                <svg className="w-full h-full" preserveAspectRatio="none" viewBox="0 0 100 100">
                  {/* Grid Lines */}
                  <line x1="0" y1="30" x2="100" y2="30" stroke="#F43F5E" strokeDasharray="2" strokeWidth="0.5" opacity="0.6" />
                  <line x1="0" y1="50" x2="100" y2="50" stroke="#64748B" strokeDasharray="1" strokeWidth="0.5" opacity="0.4" />
                  <line x1="0" y1="70" x2="100" y2="70" stroke="#10B981" strokeDasharray="2" strokeWidth="0.5" opacity="0.6" />

                  {/* RSI Series Polyline */}
                  <polyline
                    fill="none"
                    stroke="#06B6D4"
                    strokeWidth="1.2"
                    points={indicatorsData.series
                      .filter((p: IndicatorPoint) => p.rsi_14 !== null && p.rsi_14 !== undefined)
                      .slice(-60)
                      .map((p: IndicatorPoint, idx: number, arr: IndicatorPoint[]) => {
                        const x = (idx / (arr.length - 1 || 1)) * 100
                        const y = 100 - (p.rsi_14 ?? 50) // Invert for SVG coordinates
                        return `${x.toFixed(1)},${y.toFixed(1)}`
                      })
                      .join(' ')}
                  />
                </svg>
              </div>
            </Card>
          )}

          {/* Sub-Indicator Panel: MACD */}
          {activeSubPanel === 'macd' && indicatorsData && indicatorsData.series.length > 0 && (
            <Card className="bg-[#0B0E14] border-slate-800 p-3">
              <div className="flex items-center justify-between text-xs font-mono text-slate-400 mb-2 px-1">
                <span className="font-semibold text-purple-400">MACD (12, 26, 9) Histogram & Oscillators</span>
                <div className="flex items-center space-x-3 text-[11px]">
                  <span className="text-yellow-400">MACD: {latestInd?.macd?.toFixed(2) ?? '—'}</span>
                  <span className="text-blue-400">Signal: {latestInd?.macd_signal?.toFixed(2) ?? '—'}</span>
                  <span className={(latestInd?.macd_hist ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                    Hist: {latestInd?.macd_hist?.toFixed(2) ?? '—'}
                  </span>
                </div>
              </div>

              {/* Crisp SVG MACD Histogram Bars & Lines */}
              <div className="w-full h-24 bg-[#0E131F] rounded border border-slate-800 relative overflow-hidden flex items-center justify-center">
                <svg className="w-full h-full" preserveAspectRatio="none" viewBox="0 0 100 100">
                  {/* Center Zero Line */}
                  <line x1="0" y1="50" x2="100" y2="50" stroke="#64748B" strokeWidth="0.5" opacity="0.6" />

                  {/* Histogram Bars */}
                  {indicatorsData.series
                    .slice(-50)
                    .map((p: IndicatorPoint, idx: number, arr: IndicatorPoint[]) => {
                      const hist = p.macd_hist ?? 0
                      const x = (idx / (arr.length || 1)) * 100
                      const barWidth = 100 / arr.length * 0.7
                      // Scale hist relative to approx max
                      const height = Math.min(45, Math.abs(hist) * 2.5)
                      const y = hist >= 0 ? 50 - height : 50
                      const color = hist >= 0 ? '#10B981' : '#EF4444'
                      return (
                        <rect
                          key={idx}
                          x={x}
                          y={y}
                          width={barWidth}
                          height={Math.max(1, height)}
                          fill={color}
                          opacity={0.8}
                        />
                      )
                    })}
                </svg>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* 6. TAB 2: Pivot Points & S/R Clusters */}
      {activeTab === 'pivots' && (
        <div className="space-y-6">
          {/* Pivots Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {/* Standard Classic Floor Trader Pivots */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <Target className="w-4 h-4 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Classic Floor Trader Pivots</h2>
                </div>
                <Badge variant="outline" className="text-[10px] text-cyan-400">1D SESSIONS</Badge>
              </div>

              <div className="space-y-2 font-mono text-xs">
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-rose-400">
                  <span>Resistance 3 (R3):</span>
                  <span className="font-bold">{pivotsData?.r3?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-rose-400">
                  <span>Resistance 2 (R2):</span>
                  <span className="font-bold">{pivotsData?.r2?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-rose-400">
                  <span>Resistance 1 (R1):</span>
                  <span className="font-bold">{pivotsData?.r1?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1.5 bg-blue-950/30 px-2 rounded border border-blue-800/50 text-cyan-300 font-bold">
                  <span>Central Pivot (P):</span>
                  <span>{pivotsData?.pivot?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-emerald-400">
                  <span>Support 1 (S1):</span>
                  <span className="font-bold">{pivotsData?.s1?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-emerald-400">
                  <span>Support 2 (S2):</span>
                  <span className="font-bold">{pivotsData?.s2?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 text-emerald-400">
                  <span>Support 3 (S3):</span>
                  <span className="font-bold">{pivotsData?.s3?.toFixed(2) ?? '—'}</span>
                </div>
              </div>
            </Card>

            {/* Fibonacci Pivot Levels */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <Hash className="w-4 h-4 text-purple-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Fibonacci Pivots</h2>
                </div>
                <Badge variant="outline" className="text-[10px] text-purple-400">GOLDEN RATIO</Badge>
              </div>

              <div className="space-y-2 font-mono text-xs">
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-rose-400">
                  <span>Fib R3 (1.000):</span>
                  <span className="font-bold">{pivotsData?.fib_r3?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-rose-400">
                  <span>Fib R2 (0.618):</span>
                  <span className="font-bold">{pivotsData?.fib_r2?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-rose-400">
                  <span>Fib R1 (0.382):</span>
                  <span className="font-bold">{pivotsData?.fib_r1?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1.5 bg-purple-950/30 px-2 rounded border border-purple-800/50 text-purple-300 font-bold">
                  <span>Pivot Base (P):</span>
                  <span>{pivotsData?.pivot?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-emerald-400">
                  <span>Fib S1 (0.382):</span>
                  <span className="font-bold">{pivotsData?.fib_s1?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/40 text-emerald-400">
                  <span>Fib S2 (0.618):</span>
                  <span className="font-bold">{pivotsData?.fib_s2?.toFixed(2) ?? '—'}</span>
                </div>
                <div className="flex justify-between py-1 text-emerald-400">
                  <span>Fib S3 (1.000):</span>
                  <span className="font-bold">{pivotsData?.fib_s3?.toFixed(2) ?? '—'}</span>
                </div>
              </div>
            </Card>

            {/* Central Pivot Range (CPR) */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <Compass className="w-4 h-4 text-amber-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Central Pivot Range (CPR)</h2>
                </div>
                <Badge variant="outline" className="text-[10px] text-amber-400">MARKET BIAS</Badge>
              </div>

              {cprMetrics ? (
                <div className="space-y-4 font-mono text-xs">
                  <div className="bg-slate-900/80 p-3 rounded border border-slate-800 space-y-2">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Top Central (TC):</span>
                      <span className="font-bold text-slate-200">{cprMetrics.tc.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-cyan-400 font-semibold">Central Pivot (P):</span>
                      <span className="font-bold text-cyan-300">{cprMetrics.pivot.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Bottom Central (BC):</span>
                      <span className="font-bold text-slate-200">{cprMetrics.bc.toFixed(2)}</span>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between text-slate-400">
                      <span>CPR Width:</span>
                      <span className="text-white font-semibold">{cprMetrics.width.toFixed(2)} pts ({cprMetrics.widthPct.toFixed(2)}%)</span>
                    </div>
                    <div className="flex justify-between items-center text-slate-400">
                      <span>Classification:</span>
                      <span className="px-2 py-0.5 rounded bg-blue-500/20 text-blue-300 font-semibold border border-blue-500/30">
                        {cprMetrics.classification}
                      </span>
                    </div>
                  </div>

                  <div className="text-[11px] text-slate-500 leading-relaxed font-sans">
                    Narrow CPR indicates high probability of a directional trend day. Wide CPR indicates likelihood of consolidation and rangebound chop.
                  </div>
                </div>
              ) : (
                <div className="py-8 text-center text-slate-500 text-xs">
                  Awaiting daily session levels to calculate CPR.
                </div>
              )}
            </Card>
          </div>

          {/* Support & Resistance Clusters Table */}
          <Card className="bg-[#0E131F] border-slate-800 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
              <div className="flex items-center space-x-2">
                <Layers className="w-4 h-4 text-emerald-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Algorithmic Support & Resistance Clusters
                </h2>
              </div>
              <span className="text-xs font-mono text-slate-400">
                Derived from confirmed swings without lookahead bias
              </span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Supports Table */}
              <div>
                <h3 className="text-xs font-semibold text-emerald-400 uppercase font-mono mb-2 flex items-center">
                  <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                  Key Support Zones ({supportResistance?.supports?.length ?? 0})
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs font-mono">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400 text-[11px]">
                        <th className="py-2 px-2">Price Level</th>
                        <th className="py-2 px-2 text-center">Touches</th>
                        <th className="py-2 px-2 text-center">Strength</th>
                        <th className="py-2 px-2 text-right">Last Touch</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-300">
                      {supportResistance?.supports?.map((sup, idx) => (
                        <tr key={idx} className="hover:bg-slate-900/50">
                          <td className="py-2 px-2 font-bold text-emerald-400">{sup.price.toFixed(2)}</td>
                          <td className="py-2 px-2 text-center">{sup.touch_count}x</td>
                          <td className="py-2 px-2 text-center">
                            <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400">
                              {Math.round(sup.strength * 100)}%
                            </span>
                          </td>
                          <td className="py-2 px-2 text-right text-slate-400">
                            {new Date(sup.last_touch).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                          </td>
                        </tr>
                      ))}
                      {(!supportResistance?.supports || supportResistance.supports.length === 0) && (
                        <tr>
                          <td colSpan={4} className="py-6 text-center text-slate-500">No support zones formed yet.</td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Resistances Table */}
              <div>
                <h3 className="text-xs font-semibold text-rose-400 uppercase font-mono mb-2 flex items-center">
                  <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                  Key Resistance Zones ({supportResistance?.resistances?.length ?? 0})
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs font-mono">
                    <thead>
                      <tr className="border-b border-slate-800 text-slate-400 text-[11px]">
                        <th className="py-2 px-2">Price Level</th>
                        <th className="py-2 px-2 text-center">Touches</th>
                        <th className="py-2 px-2 text-center">Strength</th>
                        <th className="py-2 px-2 text-right">Last Touch</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-300">
                      {supportResistance?.resistances?.map((res, idx) => (
                        <tr key={idx} className="hover:bg-slate-900/50">
                          <td className="py-2 px-2 font-bold text-rose-400">{res.price.toFixed(2)}</td>
                          <td className="py-2 px-2 text-center">{res.touch_count}x</td>
                          <td className="py-2 px-2 text-center">
                            <span className="px-1.5 py-0.5 rounded bg-rose-500/10 text-rose-400">
                              {Math.round(res.strength * 100)}%
                            </span>
                          </td>
                          <td className="py-2 px-2 text-right text-slate-400">
                            {new Date(res.last_touch).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                          </td>
                        </tr>
                      ))}
                      {(!supportResistance?.resistances || supportResistance.resistances.length === 0) && (
                        <tr>
                          <td colSpan={4} className="py-6 text-center text-slate-500">No resistance zones formed yet.</td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* 7. TAB 3: Candlestick Patterns & Market Structure */}
      {activeTab === 'patterns' && (
        <div className="space-y-6">
          {/* Top Row: Market Structure Overview & Trend Diagnosis */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Market Structure Diagnostic */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <Compass className="w-4 h-4 text-blue-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Session Structure Diagnostic</h2>
                </div>
                <Badge variant="outline" className="text-[10px] text-blue-400 font-mono">
                  {timeframe.toUpperCase()} TIMEFRAME
                </Badge>
              </div>

              <div className="space-y-3 font-mono text-xs">
                {/* Previous Day Levels */}
                <div className="bg-slate-900/80 p-3 rounded border border-slate-800">
                  <div className="text-[11px] font-bold text-slate-400 mb-2 uppercase">Previous Session Levels</div>
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <span className="text-[10px] text-slate-500 block">PD High (PDH)</span>
                      <span className="text-emerald-400 font-bold">{marketStructure?.previous_day?.pdh?.toFixed(2) ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 block">PD Low (PDL)</span>
                      <span className="text-rose-400 font-bold">{marketStructure?.previous_day?.pdl?.toFixed(2) ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 block">PD Close (PDC)</span>
                      <span className="text-slate-200 font-bold">{marketStructure?.previous_day?.pdc?.toFixed(2) ?? '—'}</span>
                    </div>
                  </div>
                </div>

                {/* Opening Range (ORB) */}
                <div className="bg-slate-900/80 p-3 rounded border border-slate-800">
                  <div className="text-[11px] font-bold text-slate-400 mb-2 uppercase">Initial 30m Opening Range</div>
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <span className="text-[10px] text-slate-500 block">ORB High</span>
                      <span className="text-emerald-400 font-bold">{marketStructure?.opening_range?.high?.toFixed(2) ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 block">ORB Low</span>
                      <span className="text-rose-400 font-bold">{marketStructure?.opening_range?.low?.toFixed(2) ?? '—'}</span>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 block">Range Points</span>
                      <span className="text-sky-400 font-bold">{marketStructure?.opening_range?.range?.toFixed(2) ?? '—'}</span>
                    </div>
                  </div>
                </div>

                {/* Gap Classification */}
                <div className="bg-slate-900/80 p-3 rounded border border-slate-800 flex justify-between items-center">
                  <div>
                    <span className="text-[10px] text-slate-500 block">Session Gap</span>
                    <span className="font-bold text-slate-200">
                      {marketStructure?.gap?.type || 'FLAT OPEN'} ({marketStructure?.gap?.points?.toFixed(2) ?? '0.00'} pts)
                    </span>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[11px]">
                    {marketStructure?.gap?.filled ? 'GAP FILLED' : 'GAP OPEN'}
                  </span>
                </div>
              </div>
            </Card>

            {/* Trend Conviction & Structural Reasons */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <TrendingUp className="w-4 h-4 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Trend Classification & Rationale</h2>
                </div>
                <span className={`px-2 py-0.5 rounded text-xs font-mono font-bold ${
                  marketStructure?.trend?.trend === 'BULLISH'
                    ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                    : marketStructure?.trend?.trend === 'BEARISH'
                    ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                    : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                }`}>
                  {marketStructure?.trend?.trend || 'SIDEWAYS'}
                </span>
              </div>

              <div className="space-y-4">
                <div className="bg-slate-900/80 p-3 rounded border border-slate-800 flex justify-between items-center font-mono text-xs">
                  <div>
                    <span className="text-slate-400">Conviction Score:</span>
                    <span className="text-white font-bold ml-1.5">{marketStructure?.trend?.score ?? 0} / 5</span>
                  </div>
                  <div className="text-slate-400">
                    Confidence: <span className="text-cyan-400 font-bold">{Math.round((marketStructure?.trend?.conviction ?? 0) * 100)}%</span>
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2 font-mono">
                    Deterministic Model Criteria
                  </h3>
                  <div className="space-y-1.5">
                    {marketStructure?.trend?.reasons?.map((reason, idx) => (
                      <div key={idx} className="flex items-center space-x-2 text-xs font-mono text-slate-300 bg-slate-900/40 p-2 rounded border border-slate-800/60">
                        <ChevronRight className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                        <span>{reason}</span>
                      </div>
                    ))}
                    {(!marketStructure?.trend?.reasons || marketStructure.trend.reasons.length === 0) && (
                      <div className="text-xs text-slate-500 font-mono py-3">
                        Awaiting trend classification engine feedback.
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </Card>
          </div>

          {/* Detected Candlestick Patterns Feed Table */}
          <Card className="bg-[#0E131F] border-slate-800 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
              <div className="flex items-center space-x-2">
                <Layers className="w-4 h-4 text-purple-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Algorithmic Candlestick Pattern Detections
                </h2>
              </div>
              <span className="text-xs font-mono text-slate-400">
                {candlePatterns?.total_patterns ?? 0} Patterns Formed on Candle Close
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 text-[11px] uppercase">
                    <th className="py-2.5 px-3">Pattern</th>
                    <th className="py-2.5 px-3">Direction</th>
                    <th className="py-2.5 px-3 text-right">Price</th>
                    <th className="py-2.5 px-3 text-center">Confidence</th>
                    <th className="py-2.5 px-3">Timestamp</th>
                    <th className="py-2.5 px-3">Criteria Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-300">
                  {candlePatterns?.patterns?.slice().reverse().map((pat, idx) => {
                    const isBull = pat.direction === 'BULLISH'
                    const isBear = pat.direction === 'BEARISH'
                    return (
                      <tr key={idx} className="hover:bg-slate-900/50 transition-colors">
                        <td className="py-2.5 px-3 font-bold text-white">{pat.pattern_name.replace(/_/g, ' ')}</td>
                        <td className="py-2.5 px-3">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            isBull
                              ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                              : isBear
                              ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                              : 'bg-slate-800 text-slate-300'
                          }`}>
                            {pat.direction}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-right font-bold text-slate-200">{pat.price.toFixed(2)}</td>
                        <td className="py-2.5 px-3 text-center text-cyan-400">{Math.round(pat.confidence * 100)}%</td>
                        <td className="py-2.5 px-3 text-slate-400">
                          {new Date(pat.timestamp).toLocaleString('en-IN', {
                            dateStyle: 'short',
                            timeStyle: 'short',
                            timeZone: 'Asia/Kolkata',
                          })}
                        </td>
                        <td className="py-2.5 px-3 text-slate-400 font-sans max-w-md truncate" title={pat.details}>
                          {pat.details}
                        </td>
                      </tr>
                    )
                  })}
                  {(!candlePatterns?.patterns || candlePatterns.patterns.length === 0) && (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-500">
                        No candlestick patterns identified in recent window.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* 8. Mandatory Heuristic & Regulatory Disclaimer Banner */}
      <div className="bg-amber-950/20 border border-amber-900/40 rounded-lg p-3.5 flex items-start space-x-3 text-xs text-amber-300/90 font-mono">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-amber-300 font-semibold">HEURISTIC & REGULATORY NOTICE:</strong> Technical indicators, support/resistance clusters, and pattern detections reflect deterministic mathematical models computed on historical and synthetic price series. They do not constitute investment advice, trade recommendations, or guarantees of future market trajectory. All calculations are executed strictly for personal study and simulated paper-trading research.
        </div>
      </div>
    </div>
  )
}
