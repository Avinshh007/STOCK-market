import React, { useState, useEffect, useCallback, useRef } from 'react'
import {
  Activity,
  Play,
  Square,
  RefreshCw,
  Clock,
  Database,
  ShieldAlert,
  Wifi,
  WifiOff,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  BarChart3,
  Search,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { CandlestickChart } from '@/components/charts/CandlestickChart'
import type {
  CandleItem,
  CandlesResponse,
  MarketFeedStatus,
  DataQualitySummary,
  LatestQuote,
  SimulationControlResponse,
} from '@/types/marketData'

const PRESET_INSTRUMENTS = [
  { key: 'NSE_INDEX|Nifty 50', symbol: 'NIFTY 50', type: 'INDEX' },
  { key: 'NSE_INDEX|Nifty Bank', symbol: 'BANK NIFTY', type: 'INDEX' },
  { key: 'NSE_EQ|INE002A01018', symbol: 'RELIANCE', type: 'EQUITY' },
  { key: 'NSE_EQ|INE467B01029', symbol: 'TCS', type: 'EQUITY' },
  { key: 'NSE_EQ|INE040A01034', symbol: 'HDFCBANK', type: 'EQUITY' },
  { key: 'NSE_EQ|INE009A01021', symbol: 'INFY', type: 'EQUITY' },
]

const TIMEFRAMES = [
  { label: '1m', value: '1m' },
  { label: '5m', value: '5m' },
  { label: '15m', value: '15m' },
  { label: '30m', value: '30m' },
  { label: '1h', value: '1h' },
  { label: '1d', value: '1d' },
]

export const MarketDataMonitor: React.FC = () => {
  // Selection state
  const [selectedInstrument, setSelectedInstrument] = useState<string>('NSE_INDEX|Nifty 50')
  const [timeframe, setTimeframe] = useState<string>('5m')
  const [candleLimit, setCandleLimit] = useState<number>(250)
  const [customKeyInput, setCustomKeyInput] = useState<string>('')
  const [showCustomInput, setShowCustomInput] = useState<boolean>(false)

  // Data states
  const [candles, setCandles] = useState<CandleItem[]>([])
  const [latestQuote, setLatestQuote] = useState<LatestQuote | null>(null)
  const [feedStatus, setFeedStatus] = useState<MarketFeedStatus | null>(null)
  const [dataQuality, setDataQuality] = useState<DataQualitySummary | null>(null)

  // Loading & operation states
  const [loading, setLoading] = useState<boolean>(true)
  const [togglingSimulation, setTogglingSimulation] = useState<boolean>(false)
  const [wsConnected, setWsConnected] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  const wsRef = useRef<WebSocket | null>(null)

  // 1. Fetch historical candles for selected instrument & timeframe
  const fetchCandles = useCallback(async (instrumentKey: string, tf: string, limit: number) => {
    try {
      const response = await apiClient.get<CandlesResponse>('/market/candles', {
        params: {
          instrument_key: instrumentKey,
          timeframe: tf,
          page: 1,
          page_size: limit,
        },
      })
      if (response.data && Array.isArray(response.data.candles)) {
        setCandles(response.data.candles)
      }
    } catch (err: unknown) {
      console.error('Failed to fetch candles:', err)
      setError('Unable to load candle history for ' + instrumentKey)
    }
  }, [])

  // 2. Fetch latest snapshot quote
  const fetchLatestQuote = useCallback(async (instrumentKey: string) => {
    try {
      const response = await apiClient.get<LatestQuote[]>('/market/latest', {
        params: { instrument_key: instrumentKey },
      })
      if (response.data && response.data.length > 0) {
        setLatestQuote(response.data[0])
      }
    } catch (err: unknown) {
      console.error('Failed to fetch latest quote:', err)
    }
  }, [])

  // 3. Fetch Feed Status
  const fetchFeedStatus = useCallback(async () => {
    try {
      const response = await apiClient.get<MarketFeedStatus>('/market/status')
      setFeedStatus(response.data)
    } catch (err: unknown) {
      console.error('Failed to fetch feed status:', err)
    }
  }, [])

  // 4. Fetch Data Quality Telemetry
  const fetchDataQuality = useCallback(async (instrumentKey: string) => {
    try {
      const response = await apiClient.get<DataQualitySummary>('/market/data-quality', {
        params: { instrument_key: instrumentKey },
      })
      setDataQuality(response.data)
    } catch (err: unknown) {
      console.error('Failed to fetch data quality:', err)
    }
  }, [])

  // Primary data load trigger
  const loadAllData = useCallback(async () => {
    setLoading(true)
    setError(null)
    await Promise.all([
      fetchCandles(selectedInstrument, timeframe, candleLimit),
      fetchLatestQuote(selectedInstrument),
      fetchFeedStatus(),
      fetchDataQuality(selectedInstrument),
    ])
    setLoading(false)
  }, [selectedInstrument, timeframe, candleLimit, fetchCandles, fetchLatestQuote, fetchFeedStatus, fetchDataQuality])

  useEffect(() => {
    loadAllData()
  }, [loadAllData])

  // Toggle Live Simulation (Start / Stop)
  const handleToggleSimulation = async () => {
    if (!feedStatus) return
    setTogglingSimulation(true)
    try {
      const action = feedStatus.is_simulating ? 'stop' : 'start'
      const response = await apiClient.post<SimulationControlResponse>(`/market/simulation/${action}`)
      if (response.data.success) {
        await fetchFeedStatus()
      }
    } catch (err: unknown) {
      console.error('Failed to toggle simulation:', err)
    } finally {
      setTogglingSimulation(false)
    }
  }

  // WebSocket Live Streaming Connection
  useEffect(() => {
    let socket: WebSocket | null = null
    let reconnectTimeout: ReturnType<typeof setTimeout> | null = null
    let isUnmounted = false

    const connectWs = () => {
      try {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
        // Backend FastAPI runs on 127.0.0.1:8000
        const wsUrl = `${protocol}//127.0.0.1:8000/api/v1/market/ws`
        socket = new WebSocket(wsUrl)
        wsRef.current = socket

        socket.onopen = () => {
          if (isUnmounted) return
          setWsConnected(true)
        }

        socket.onmessage = (event) => {
          if (isUnmounted) return
          try {
            const data = JSON.parse(event.data)
            if (data.type === 'TICK' && Array.isArray(data.ticks)) {
              // Find matching tick for active instrument
              const matchingTick = data.ticks.find((t: LatestQuote) => t.instrument_key === selectedInstrument)
              if (matchingTick) {
                setLatestQuote(matchingTick)
              }
            } else if (data.type === 'SNAPSHOT' && Array.isArray(data.quotes)) {
              const matchingQuote = data.quotes.find((q: LatestQuote) => q.instrument_key === selectedInstrument)
              if (matchingQuote) {
                setLatestQuote(matchingQuote)
              }
            } else if (data.type === 'CANDLE_CLOSED' && data.candle?.instrument_key === selectedInstrument) {
              // Append new candle or re-fetch
              fetchCandles(selectedInstrument, timeframe, candleLimit)
            }
          } catch (e) {
            console.error('Error parsing WS message:', e)
          }
        }

        socket.onclose = () => {
          if (isUnmounted) return
          setWsConnected(false)
          // Attempt auto-reconnect after 3 seconds
          reconnectTimeout = setTimeout(connectWs, 3000)
        }

        socket.onerror = () => {
          if (isUnmounted) return
          setWsConnected(false)
          socket?.close()
        }
      } catch (err) {
        console.error('WebSocket connection error:', err)
      }
    }

    connectWs()

    return () => {
      isUnmounted = true
      if (reconnectTimeout) clearTimeout(reconnectTimeout)
      if (socket) {
        socket.close()
      }
    }
  }, [selectedInstrument, timeframe, candleLimit, fetchCandles])

  // Periodic Telemetry Poll (every 5 seconds)
  useEffect(() => {
    const interval = setInterval(() => {
      fetchFeedStatus()
      fetchDataQuality(selectedInstrument)
    }, 5000)
    return () => clearInterval(interval)
  }, [fetchFeedStatus, fetchDataQuality, selectedInstrument])

  // Custom key submit
  const handleCustomKeySubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (customKeyInput.trim()) {
      setSelectedInstrument(customKeyInput.trim())
      setShowCustomInput(false)
      setCustomKeyInput('')
    }
  }

  // Format price helper
  const formatPrice = (val?: number | null) => {
    if (val === undefined || val === null || isNaN(val)) return '—'
    return val.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  }

  return (
    <div className="space-y-6 max-w-[1720px] mx-auto pb-12">
      {/* 1. Header & Live Telemetry Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyan-400 uppercase tracking-wider mb-1">
            <Activity className="w-3.5 h-3.5 animate-pulse" />
            <span>Module 04 / Market Data & Feed Monitor</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-100 flex items-center space-x-3">
            <span>Market Data & Live Streaming Feed</span>
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Real-time simulated tick engine, multi-timeframe OHLCV candle aggregator, and feed integrity telemetry
          </p>
        </div>

        {/* Status Badges & Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Provenance Badge */}
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse" />
            SIMULATED TEST DATA
          </span>

          {/* Broker Badge */}
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-slate-800/80 border border-slate-700 text-slate-300 text-xs font-mono">
            BROKER: SIMULATED_NO_BROKER
          </span>

          {/* WebSocket Status Indicator */}
          <span className={`inline-flex items-center px-2.5 py-1 rounded border text-xs font-mono ${
            wsConnected
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
              : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
          }`}>
            {wsConnected ? (
              <>
                <Wifi className="w-3.5 h-3.5 mr-1.5 text-emerald-400" />
                WS STREAMING (1.0s)
              </>
            ) : (
              <>
                <WifiOff className="w-3.5 h-3.5 mr-1.5 text-rose-400" />
                WS OFFLINE
              </>
            )}
          </span>

          {/* Simulation Start / Stop Button */}
          <Button
            variant={feedStatus?.is_simulating ? 'destructive' : 'primary'}
            size="sm"
            onClick={handleToggleSimulation}
            disabled={togglingSimulation}
            className="text-xs h-8"
          >
            {feedStatus?.is_simulating ? (
              <>
                <Square className="w-3 h-3 mr-1.5 fill-current" />
                Pause Feed
              </>
            ) : (
              <>
                <Play className="w-3 h-3 mr-1.5 fill-current" />
                Resume Feed
              </>
            )}
          </Button>

          {/* Manual Refresh */}
          <Button
            variant="outline"
            size="sm"
            onClick={loadAllData}
            disabled={loading}
            className="text-xs h-8"
          >
            <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* 2. Instrument & Timeframe Selection Strip */}
      <div className="bg-[#0E131F] border border-slate-800 rounded-lg p-3.5 flex flex-wrap items-center justify-between gap-4 shadow-sm">
        {/* Preset Instrument Pills */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-medium text-slate-400 mr-1 flex items-center">
            <BarChart3 className="w-3.5 h-3.5 mr-1 text-slate-500" />
            Symbol:
          </span>
          {PRESET_INSTRUMENTS.map(item => {
            const isSelected = selectedInstrument === item.key
            return (
              <button
                key={item.key}
                onClick={() => setSelectedInstrument(item.key)}
                className={`px-3 py-1.5 rounded text-xs font-medium transition-all ${
                  isSelected
                    ? 'bg-blue-600 text-white shadow-sm ring-1 ring-blue-400 font-semibold'
                    : 'bg-slate-900/80 text-slate-300 hover:bg-slate-800 hover:text-white border border-slate-800'
                }`}
              >
                {item.symbol}
              </button>
            )
          })}

          {/* Custom Instrument Button */}
          <button
            onClick={() => setShowCustomInput(!showCustomInput)}
            className={`px-2.5 py-1.5 rounded text-xs transition-colors border ${
              showCustomInput || !PRESET_INSTRUMENTS.some(p => p.key === selectedInstrument)
                ? 'bg-slate-800 border-cyan-500/50 text-cyan-300'
                : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200'
            }`}
            title="Enter custom instrument key"
          >
            <Search className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Timeframe Selector & Candle Scope */}
        <div className="flex flex-wrap items-center gap-3">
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

          {/* Candle Limit Dropdown */}
          <div className="flex items-center space-x-1.5 text-xs text-slate-400">
            <span className="text-[11px] font-mono text-slate-500">Bars:</span>
            <select
              value={candleLimit}
              onChange={(e) => setCandleLimit(Number(e.target.value))}
              aria-label="Number of candles to display"
              className="bg-slate-900 border border-slate-800 text-slate-200 rounded px-2 py-1 text-xs focus:ring-1 focus:ring-blue-500 outline-none"
            >
              <option value={100}>100 Bars</option>
              <option value={250}>250 Bars</option>
              <option value={500}>500 Bars</option>
              <option value={1000}>1000 Bars</option>
            </select>
          </div>
        </div>
      </div>

      {/* Custom Key Input Form (if toggled) */}
      {showCustomInput && (
        <form onSubmit={handleCustomKeySubmit} className="bg-slate-900/90 border border-slate-800 rounded-lg p-3 flex items-center gap-3">
          <span className="text-xs font-mono text-slate-400">Custom Instrument Key:</span>
          <input
            type="text"
            value={customKeyInput}
            onChange={(e) => setCustomKeyInput(e.target.value)}
            placeholder="e.g. NSE_EQ|INE002A01018 or NSE_INDEX|Nifty 50"
            className="flex-1 bg-[#0B0E14] border border-slate-700 rounded px-3 py-1.5 text-xs text-slate-200 font-mono focus:ring-1 focus:ring-blue-500 outline-none"
          />
          <Button type="submit" size="sm" variant="primary" className="text-xs">
            Apply Key
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={() => setShowCustomInput(false)} className="text-xs">
            Cancel
          </Button>
        </form>
      )}

      {/* 3. Hero Quote & Market Telemetry Strip */}
      <Card className="bg-[#0E131F] border-slate-800 p-4 shadow-sm">
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-4 items-center">
          {/* Active Symbol & Key */}
          <div className="col-span-2 lg:col-span-2 border-r border-slate-800/80 pr-4">
            <div className="flex items-center space-x-2">
              <span className="text-lg font-bold text-white font-mono">
                {latestQuote?.tradingsymbol || selectedInstrument.split('|')[1] || selectedInstrument}
              </span>
              <Badge variant="outline" className="text-[10px] text-slate-400 uppercase">
                {selectedInstrument.startsWith('NSE_INDEX') ? 'INDEX' : 'EQUITY'}
              </Badge>
            </div>
            <div className="text-[11px] font-mono text-slate-500 truncate mt-0.5" title={selectedInstrument}>
              {selectedInstrument}
            </div>
          </div>

          {/* LTP & Change */}
          <div className="col-span-2 lg:col-span-2 border-r border-slate-800/80 pr-4">
            <div className="text-[10px] uppercase font-mono tracking-wider text-slate-400">Last Traded Price</div>
            <div className="flex items-baseline space-x-2 mt-0.5">
              <span className="text-2xl font-bold font-mono tracking-tight text-white">
                {formatPrice(latestQuote?.last_price)}
              </span>
              {latestQuote && (
                <span className={`inline-flex items-center text-xs font-mono font-medium ${
                  latestQuote.change >= 0 ? 'text-emerald-400' : 'text-rose-400'
                }`}>
                  {latestQuote.change >= 0 ? (
                    <TrendingUp className="w-3.5 h-3.5 mr-0.5" />
                  ) : (
                    <TrendingDown className="w-3.5 h-3.5 mr-0.5" />
                  )}
                  {latestQuote.change >= 0 ? '+' : ''}{latestQuote.change.toFixed(2)} ({latestQuote.change >= 0 ? '+' : ''}{latestQuote.change_percent.toFixed(2)}%)
                </span>
              )}
            </div>
          </div>

          {/* High & Low */}
          <div className="border-r border-slate-800/80 pr-4">
            <div className="text-[10px] uppercase font-mono tracking-wider text-slate-400">Day High / Low</div>
            <div className="text-xs font-mono text-slate-200 mt-1">
              <span className="text-emerald-400 font-semibold">{formatPrice(latestQuote?.high)}</span>
              <span className="text-slate-600 mx-1">/</span>
              <span className="text-rose-400 font-semibold">{formatPrice(latestQuote?.low)}</span>
            </div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">
              Open: {formatPrice(latestQuote?.open)}
            </div>
          </div>

          {/* Day Volume */}
          <div className="border-r border-slate-800/80 pr-4">
            <div className="text-[10px] uppercase font-mono tracking-wider text-slate-400">Simulated Volume</div>
            <div className="text-sm font-bold font-mono text-sky-400 mt-0.5">
              {latestQuote?.volume ? Math.round(latestQuote.volume).toLocaleString() : '—'}
            </div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">
              Source: SIMULATED
            </div>
          </div>

          {/* Feed Freshness & Heartbeat */}
          <div>
            <div className="text-[10px] uppercase font-mono tracking-wider text-slate-400">Feed Freshness</div>
            <div className="flex items-center space-x-1.5 mt-1">
              <span className={`w-2 h-2 rounded-full ${feedStatus?.is_stale ? 'bg-amber-400' : 'bg-emerald-400 animate-pulse'}`} />
              <span className="text-xs font-mono font-medium text-slate-200">
                {feedStatus?.is_stale ? 'STALE' : 'HEALTHY'}
              </span>
            </div>
            <div className="text-[10px] font-mono text-slate-500 mt-0.5">
              Latency: {feedStatus?.stale_seconds !== undefined ? `${feedStatus.stale_seconds.toFixed(1)}s` : '0.0s'}
            </div>
          </div>
        </div>
      </Card>

      {/* 4. Interactive Candlestick Chart */}
      <div className="space-y-2">
        <div className="flex items-center justify-between px-1">
          <div className="flex items-center space-x-2 text-xs font-mono text-slate-400">
            <span className="font-semibold text-slate-200">{selectedInstrument}</span>
            <span>•</span>
            <span className="text-blue-400 uppercase font-semibold">{timeframe} Timeframe</span>
            <span>•</span>
            <span>{candles.length} Finalized Bars Loaded</span>
          </div>
          <div className="text-xs font-mono text-slate-500">
            Scroll to zoom • Drag to pan • Hover for OHLC
          </div>
        </div>

        {error ? (
          <div className="h-[420px] bg-[#0B0E14] border border-rose-900/40 rounded-lg flex flex-col items-center justify-center p-6 text-center">
            <AlertTriangle className="w-10 h-10 text-rose-500 mb-2" />
            <h3 className="text-base font-semibold text-slate-200">Data Retrieval Issue</h3>
            <p className="text-xs text-rose-400 mt-1 max-w-md">{error}</p>
            <Button size="sm" variant="outline" onClick={loadAllData} className="mt-4 text-xs">
              Retry Data Request
            </Button>
          </div>
        ) : (
          <CandlestickChart
            candles={candles}
            height={440}
            showVolume={true}
            watermarkText="SIMULATED MARKET DATA"
          />
        )}
      </div>

      {/* 5. Lower Grid: Data Quality Telemetry & Recent Candle Audit */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Data Quality & Feed Diagnostics */}
        <Card className="bg-[#0E131F] border-slate-800 p-5">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
            <div className="flex items-center space-x-2">
              <Database className="w-4 h-4 text-cyan-400" />
              <h2 className="text-sm font-semibold text-slate-100">Data Quality & Telemetry Audit</h2>
            </div>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
              AUDIT STATUS: {dataQuality?.freshness_status || 'HEALTHY'}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-5">
            <div className="bg-slate-900/80 p-3 rounded border border-slate-800/80">
              <span className="text-[10px] font-mono text-slate-400 uppercase">Total Anomalies</span>
              <div className="text-xl font-bold font-mono text-emerald-400 mt-0.5">
                {dataQuality?.total_anomalies ?? 0}
              </div>
              <span className="text-[10px] text-slate-500">Zero price corruptions</span>
            </div>

            <div className="bg-slate-900/80 p-3 rounded border border-slate-800/80">
              <span className="text-[10px] font-mono text-slate-400 uppercase">Feed Stale State</span>
              <div className="text-xl font-bold font-mono text-slate-200 mt-0.5">
                {dataQuality?.is_feed_stale ? 'STALE' : 'HEALTHY'}
              </div>
              <span className="text-[10px] text-slate-500">&lt; 10s tick interval</span>
            </div>

            <div className="bg-slate-900/80 p-3 rounded border border-slate-800/80">
              <span className="text-[10px] font-mono text-slate-400 uppercase">Active Instruments</span>
              <div className="text-xl font-bold font-mono text-cyan-400 mt-0.5">
                {feedStatus?.active_instruments?.length ?? 6}
              </div>
              <span className="text-[10px] text-slate-500">Live simulation feed</span>
            </div>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-semibold text-slate-300">Feed Engine Information</div>
            <div className="bg-slate-900/60 rounded border border-slate-800/60 p-3 font-mono text-xs space-y-1.5 text-slate-400">
              <div className="flex justify-between">
                <span>Feed Provider:</span>
                <span className="text-slate-200">{feedStatus?.feed_provider || 'SimulatedWebSocketFeedProvider'}</span>
              </div>
              <div className="flex justify-between">
                <span>Simulation Active:</span>
                <span className={feedStatus?.is_simulating ? 'text-emerald-400' : 'text-amber-400'}>
                  {feedStatus?.is_simulating ? 'TRUE (Active Tick Generation)' : 'FALSE (Paused)'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Error Count:</span>
                <span className="text-slate-200">{feedStatus?.error_count ?? 0} errors</span>
              </div>
              <div className="flex justify-between">
                <span>Last Telemetry Heartbeat:</span>
                <span className="text-slate-200">
                  {feedStatus?.last_tick_at ? new Date(feedStatus.last_tick_at).toLocaleTimeString() : 'Awaiting ticks'}
                </span>
              </div>
            </div>
          </div>
        </Card>

        {/* Right: Recent Finalized Candle Feed Table */}
        <Card className="bg-[#0E131F] border-slate-800 p-5">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
            <div className="flex items-center space-x-2">
              <BarChart3 className="w-4 h-4 text-blue-400" />
              <h2 className="text-sm font-semibold text-slate-100">Recent Finalized Candle Bars</h2>
            </div>
            <span className="text-[11px] font-mono text-slate-400">
              Top 8 Recent {timeframe} Bars
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 text-[11px] uppercase">
                  <th className="py-2 px-2">Time</th>
                  <th className="py-2 px-2 text-right">Open</th>
                  <th className="py-2 px-2 text-right">High</th>
                  <th className="py-2 px-2 text-right">Low</th>
                  <th className="py-2 px-2 text-right">Close</th>
                  <th className="py-2 px-2 text-right">Volume</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-300">
                {candles.slice(-8).reverse().map((candle, idx) => {
                  const isGreen = candle.close >= candle.open
                  const timeFormatted = new Date(candle.timestamp).toLocaleTimeString('en-IN', {
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                  return (
                    <tr key={idx} className="hover:bg-slate-900/50 transition-colors">
                      <td className="py-2 px-2 text-slate-400">{timeFormatted}</td>
                      <td className="py-2 px-2 text-right">{candle.open.toFixed(2)}</td>
                      <td className="py-2 px-2 text-right text-emerald-400">{candle.high.toFixed(2)}</td>
                      <td className="py-2 px-2 text-right text-rose-400">{candle.low.toFixed(2)}</td>
                      <td className={`py-2 px-2 text-right font-medium ${isGreen ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {candle.close.toFixed(2)}
                      </td>
                      <td className="py-2 px-2 text-right text-sky-400">{Math.round(candle.volume).toLocaleString()}</td>
                    </tr>
                  )
                })}
                {candles.length === 0 && (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-slate-500">
                      No candle data available.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* 6. Mandatory Simulation Disclaimer Banner */}
      <div className="bg-amber-950/20 border border-amber-900/40 rounded-lg p-3.5 flex items-start space-x-3 text-xs text-amber-300/90 font-mono">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-amber-300 font-semibold">DATA PROVENANCE NOTICE:</strong> All quotes, multi-timeframe candles, and price ticks generated in this monitor are derived from the local synthetic simulation engine. They reflect stochastic mathematical models rather than verified live NSE/BSE feeds. Broker connection remains strictly in simulated offline paper-trading mode (`SIMULATED_NO_BROKER`).
        </div>
      </div>
    </div>
  )
}
