import React, { useState, useEffect, useCallback, useMemo } from 'react'
import {
  Layers,
  RefreshCw,
  Sliders,
  ShieldAlert,
  AlertTriangle,
  Flame,
  Scale,
  TrendingUp,
  Info,
  Calendar,
  Building,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import type {
  OptionChainResponse,
  OptionChainRow,
  PCRResponse,
  MaxPainResponse,
  OIAnalysisResponse,
  IVAnalysisResponse,
  ExpiryAnalysisResponse,
  ExpiryOverviewItem,
  OptionStrikeItem,
} from '@/types/options'

const SUPPORTED_DERIVATIVES = [
  { key: 'NSE_INDEX|Nifty 50', symbol: 'NIFTY 50', type: 'INDEX', settlement: 'CASH_SETTLED', defaultLot: 25 },
  { key: 'NSE_INDEX|Nifty Bank', symbol: 'BANK NIFTY', type: 'INDEX', settlement: 'CASH_SETTLED', defaultLot: 15 },
  { key: 'NSE_EQ|INE002A01018', symbol: 'RELIANCE', type: 'STOCK', settlement: 'PHYSICAL_DELIVERY', defaultLot: 250 },
  { key: 'NSE_EQ|INE467B01029', symbol: 'TCS', type: 'STOCK', settlement: 'PHYSICAL_DELIVERY', defaultLot: 175 },
]

type ActiveTab = 'chain' | 'oi_maxpain' | 'iv_expiry'

export const OptionsAnalytics: React.FC = () => {
  // Navigation & selection
  const [selectedUnderlying, setSelectedUnderlying] = useState<string>('NSE_INDEX|Nifty 50')
  const [selectedExpiry, setSelectedExpiry] = useState<string>('')
  const [activeTab, setActiveTab] = useState<ActiveTab>('chain')
  const [strikeRange, setStrikeRange] = useState<number>(10) // +/- 10 strikes around ATM
  const [showGreeks, setShowGreeks] = useState<boolean>(true)
  const [showBidAsk, setShowBidAsk] = useState<boolean>(false)

  // Data states
  const [chainData, setChainData] = useState<OptionChainResponse | null>(null)
  const [pcrData, setPcrData] = useState<PCRResponse | null>(null)
  const [maxPainData, setMaxPainData] = useState<MaxPainResponse | null>(null)
  const [oiAnalysis, setOiAnalysis] = useState<OIAnalysisResponse | null>(null)
  const [ivAnalysis, setIvAnalysis] = useState<IVAnalysisResponse | null>(null)
  const [expiryAnalysis, setExpiryAnalysis] = useState<ExpiryAnalysisResponse | null>(null)

  // State
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  // 1. Fetch upcoming expiries for the underlying
  const fetchExpiries = useCallback(async (underlyingKey: string) => {
    try {
      const resp = await apiClient.get<ExpiryAnalysisResponse>('/options/expiry-analysis', {
        params: { underlying_key: underlyingKey },
      })
      setExpiryAnalysis(resp.data)
      if (resp.data.expiries && resp.data.expiries.length > 0) {
        // Default to first expiry if none selected or not in list
        const expStr = resp.data.expiries[0].expiry.split('T')[0]
        setSelectedExpiry(prev => {
          const match = resp.data.expiries.some(e => e.expiry.startsWith(prev))
          return match && prev ? prev : expStr
        })
      }
    } catch (err) {
      console.error('Failed to fetch expiries:', err)
    }
  }, [])

  // 2. Fetch Option Chain
  const fetchOptionChain = useCallback(async (underlyingKey: string, expiry?: string) => {
    try {
      const params: Record<string, string> = { underlying_key: underlyingKey }
      if (expiry) params.expiry = expiry
      const resp = await apiClient.get<OptionChainResponse>('/options/chain', { params })
      setChainData(resp.data)
    } catch (err) {
      console.error('Failed to fetch option chain:', err)
      setError('Unable to load option chain for ' + underlyingKey)
    }
  }, [])

  // 3. Fetch PCR
  const fetchPCR = useCallback(async (underlyingKey: string, expiry?: string) => {
    try {
      const params: Record<string, string> = { underlying_key: underlyingKey }
      if (expiry) params.expiry = expiry
      const resp = await apiClient.get<PCRResponse>('/options/pcr', { params })
      setPcrData(resp.data)
    } catch (err) {
      console.error('Failed to fetch PCR:', err)
    }
  }, [])

  // 4. Fetch Max Pain
  const fetchMaxPain = useCallback(async (underlyingKey: string, expiry?: string) => {
    try {
      const params: Record<string, string> = { underlying_key: underlyingKey }
      if (expiry) params.expiry = expiry
      const resp = await apiClient.get<MaxPainResponse>('/options/max-pain', { params })
      setMaxPainData(resp.data)
    } catch (err) {
      console.error('Failed to fetch Max Pain:', err)
    }
  }, [])

  // 5. Fetch Open Interest Analytics
  const fetchOIAnalysis = useCallback(async (underlyingKey: string, expiry?: string) => {
    try {
      const params: Record<string, string> = { underlying_key: underlyingKey }
      if (expiry) params.expiry = expiry
      const resp = await apiClient.get<OIAnalysisResponse>('/options/oi-analysis', { params })
      setOiAnalysis(resp.data)
    } catch (err) {
      console.error('Failed to fetch OI analysis:', err)
    }
  }, [])

  // 6. Fetch IV & Skew Analysis
  const fetchIVAnalysis = useCallback(async (underlyingKey: string, expiry?: string) => {
    try {
      const params: Record<string, string> = { underlying_key: underlyingKey }
      if (expiry) params.expiry = expiry
      const resp = await apiClient.get<IVAnalysisResponse>('/options/iv-analysis', { params })
      setIvAnalysis(resp.data)
    } catch (err) {
      console.error('Failed to fetch IV analysis:', err)
    }
  }, [])

  // Master Loader
  const loadAllData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      await fetchExpiries(selectedUnderlying)
      await Promise.all([
        fetchOptionChain(selectedUnderlying, selectedExpiry),
        fetchPCR(selectedUnderlying, selectedExpiry),
        fetchMaxPain(selectedUnderlying, selectedExpiry),
        fetchOIAnalysis(selectedUnderlying, selectedExpiry),
        fetchIVAnalysis(selectedUnderlying, selectedExpiry),
      ])
    } catch (err: unknown) {
      console.error('Error loading options analytics suite:', err)
      setError('Encountered an issue loading options analytics data.')
    } finally {
      setLoading(false)
    }
  }, [
    selectedUnderlying,
    selectedExpiry,
    fetchExpiries,
    fetchOptionChain,
    fetchPCR,
    fetchMaxPain,
    fetchOIAnalysis,
    fetchIVAnalysis,
  ])

  useEffect(() => {
    loadAllData()
  }, [loadAllData])

  // Filter strikes based on strikeRange around ATM
  const filteredChainRows = useMemo(() => {
    if (!chainData || !chainData.chain) return []
    const rows = chainData.chain
    if (strikeRange === 0) return rows // All strikes

    const atmIdx = rows.findIndex(r => r.is_atm)
    if (atmIdx === -1) return rows

    const start = Math.max(0, atmIdx - strikeRange)
    const end = Math.min(rows.length, atmIdx + strikeRange + 1)
    return rows.slice(start, end)
  }, [chainData, strikeRange])

  // Helper formatting functions
  const fmtNumber = (val?: number | null, decimals = 2) => {
    if (val === undefined || val === null || isNaN(val)) return '—'
    return val.toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
  }

  const fmtQty = (val?: number | null) => {
    if (val === undefined || val === null || isNaN(val)) return '—'
    return Math.round(val).toLocaleString('en-IN')
  }

  // Buildup Badge styling
  const renderBuildupBadge = (buildup: string) => {
    switch (buildup) {
      case 'LONG_BUILDUP':
        return <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-emerald-500/20 text-emerald-400 font-semibold">Long Buildup</span>
      case 'SHORT_BUILDUP':
        return <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-rose-500/20 text-rose-400 font-semibold">Short Buildup</span>
      case 'SHORT_COVERING':
        return <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-cyan-500/20 text-cyan-400 font-semibold">Short Covering</span>
      case 'LONG_UNWINDING':
        return <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-amber-500/20 text-amber-400 font-semibold">Long Unwinding</span>
      default:
        return <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-800 text-slate-400">Neutral</span>
    }
  }

  return (
    <div className="space-y-6 max-w-[1720px] mx-auto pb-12">
      {/* 1. Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyan-400 uppercase tracking-wider mb-1">
            <Layers className="w-3.5 h-3.5" />
            <span>Module 06 / Options Analytics & Derivatives Engine</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-100 flex items-center space-x-3">
            <span>Options Chain, Greeks & Derivative Intelligence</span>
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Normalized 31-strike matrix, Black-Scholes Greeks, Open Interest walls, and theoretical Max Pain settlement modeling
          </p>
        </div>

        {/* Provenance & Action Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse" />
            SIMULATED TEST DATA
          </span>
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-slate-800/80 border border-slate-700 text-slate-300 text-xs font-mono">
            BROKER: SIMULATED_NO_BROKER
          </span>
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

      {/* Error alert */}
      {error && (
        <div className="bg-rose-950/20 border border-rose-900/40 rounded-lg p-3 text-xs text-rose-300 font-mono flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 text-rose-400" />
            <span>{error}</span>
          </div>
          <Button size="sm" variant="outline" onClick={loadAllData} className="text-xs h-7">Retry</Button>
        </div>
      )}

      {/* 2. Underlying & Expiry Selector Bar */}
      <div className="bg-[#0E131F] border border-slate-800 rounded-lg p-3.5 flex flex-wrap items-center justify-between gap-4 shadow-sm">
        {/* Underlying Selector */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-medium text-slate-400 mr-1 flex items-center">
            <Building className="w-3.5 h-3.5 mr-1 text-slate-500" />
            Derivative:
          </span>
          {SUPPORTED_DERIVATIVES.map(item => (
            <button
              key={item.key}
              onClick={() => setSelectedUnderlying(item.key)}
              className={`px-3 py-1.5 rounded text-xs font-medium transition-all ${
                selectedUnderlying === item.key
                  ? 'bg-blue-600 text-white shadow-sm ring-1 ring-blue-400 font-semibold'
                  : 'bg-slate-900/80 text-slate-300 hover:bg-slate-800 hover:text-white border border-slate-800'
              }`}
            >
              {item.symbol}
            </button>
          ))}
        </div>

        {/* Expiry & Strike Controls */}
        <div className="flex flex-wrap items-center gap-3">
          {/* Expiry Dropdown */}
          <div className="flex items-center space-x-1.5 text-xs text-slate-300 bg-slate-900 px-2 py-1 rounded border border-slate-800">
            <Calendar className="w-3.5 h-3.5 text-slate-500" />
            <span className="text-slate-400">Expiry:</span>
            <select
              value={selectedExpiry}
              onChange={(e) => setSelectedExpiry(e.target.value)}
              className="bg-transparent font-mono text-cyan-300 font-semibold outline-none cursor-pointer"
            >
              {expiryAnalysis?.expiries?.map((exp: ExpiryOverviewItem) => {
                const dateOnly = exp.expiry.split('T')[0]
                return (
                  <option key={exp.expiry} value={dateOnly} className="bg-slate-900 text-slate-200">
                    {dateOnly} ({exp.days_to_expiry.toFixed(1)} DTE)
                  </option>
                )
              })}
            </select>
          </div>

          {/* Strike Range Selector */}
          <div className="flex items-center space-x-1 bg-slate-900 p-0.5 rounded border border-slate-800 text-xs font-mono">
            <span className="text-slate-500 px-1.5">Strikes:</span>
            {[
              { label: '±5', value: 5 },
              { label: '±10', value: 10 },
              { label: '±15', value: 15 },
              { label: 'All 31', value: 0 },
            ].map(sr => (
              <button
                key={sr.value}
                onClick={() => setStrikeRange(sr.value)}
                className={`px-2 py-0.5 rounded text-[11px] transition-colors ${
                  strikeRange === sr.value ? 'bg-blue-600 text-white font-semibold' : 'text-slate-400 hover:text-white'
                }`}
              >
                {sr.label}
              </button>
            ))}
          </div>

          {/* View Toggles */}
          <div className="flex items-center space-x-2 text-xs font-mono">
            <button
              onClick={() => setShowGreeks(!showGreeks)}
              className={`px-2 py-1 rounded border transition-colors ${
                showGreeks ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-300' : 'bg-slate-900 border-slate-800 text-slate-500'
              }`}
            >
              Greeks
            </button>
            <button
              onClick={() => setShowBidAsk(!showBidAsk)}
              className={`px-2 py-1 rounded border transition-colors ${
                showBidAsk ? 'bg-blue-500/15 border-blue-500/40 text-blue-300' : 'bg-slate-900 border-slate-800 text-slate-500'
              }`}
            >
              Bid/Ask
            </button>
          </div>
        </div>
      </div>

      {/* 3. Hero Derivatives Metrics Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {/* Underlying Spot Price */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Spot Price / ATM</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-white">
              {fmtNumber(chainData?.underlying_price)}
            </span>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-cyan-500/20 text-cyan-300 font-semibold">
              ATM: {chainData?.atm_strike ?? '—'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Step: {chainData?.strike_step ?? 50} pts • Lot: {chainData?.lot_size ?? 25}
          </div>
        </Card>

        {/* Put-Call Ratio (PCR) */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Put-Call Ratio (PCR)</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-cyan-400">
              {pcrData?.pcr_oi?.toFixed(2) ?? '1.00'}
            </span>
            <span className="text-[10px] font-mono text-slate-300 px-1.5 py-0.2 rounded bg-slate-800">
              {pcrData?.pcr_oi && pcrData.pcr_oi >= 1.3 ? 'Bullish / Oversold' : pcrData?.pcr_oi && pcrData.pcr_oi <= 0.7 ? 'Bearish / Overbought' : 'Neutral'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5 truncate" title={pcrData?.interpretation}>
            Vol PCR: {pcrData?.pcr_volume?.toFixed(2) ?? '1.00'}
          </div>
        </Card>

        {/* Max Pain Strike */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Max Pain Strike</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-amber-400">
              {maxPainData?.max_pain_strike?.toFixed(0) ?? '—'}
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              Min Writer Payout
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Loss: ₹{maxPainData?.min_total_payout ? (maxPainData.min_total_payout / 10000000).toFixed(1) : '0'} Cr
          </div>
        </Card>

        {/* Call Wall (Major Resistance) */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400 flex items-center">
            <Flame className="w-3 h-3 text-rose-400 mr-1" />
            Call Wall (Resistance)
          </div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-rose-400">
              {oiAnalysis?.call_wall_strike?.toFixed(0) ?? '—'}
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              OI: {fmtQty(oiAnalysis?.call_wall_oi)}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Highest Call Open Interest
          </div>
        </Card>

        {/* Put Wall (Major Support) */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400 flex items-center">
            <Scale className="w-3 h-3 text-emerald-400 mr-1" />
            Put Wall (Support)
          </div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-emerald-400">
              {oiAnalysis?.put_wall_strike?.toFixed(0) ?? '—'}
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              OI: {fmtQty(oiAnalysis?.put_wall_oi)}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Highest Put Open Interest
          </div>
        </Card>

        {/* ATM Implied Volatility */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">ATM IV / Skew</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-purple-400">
              {ivAnalysis?.atm_iv?.toFixed(1) ?? '13.0'}%
            </span>
            <span className="text-[10px] font-mono text-slate-400">
              Skew: {ivAnalysis?.iv_skew !== undefined ? (ivAnalysis.iv_skew >= 0 ? `+${ivAnalysis.iv_skew}` : ivAnalysis.iv_skew) : '—'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            IV Rank: {ivAnalysis?.iv_percentile?.toFixed(0) ?? '43'}th Percentile
          </div>
        </Card>
      </div>

      {/* 4. Tab Navigation Strip */}
      <div className="flex border-b border-slate-800 space-x-6 text-sm font-medium">
        <button
          onClick={() => setActiveTab('chain')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'chain'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Sliders className="w-4 h-4" />
          <span>Option Chain & Greeks Ladder</span>
        </button>

        <button
          onClick={() => setActiveTab('oi_maxpain')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'oi_maxpain'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Layers className="w-4 h-4" />
          <span>Open Interest & Max Pain</span>
        </button>

        <button
          onClick={() => setActiveTab('iv_expiry')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'iv_expiry'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <TrendingUp className="w-4 h-4" />
          <span>IV Skew & Multi-Expiry Analytics</span>
        </button>
      </div>

      {/* 5. TAB 1: Option Chain & Greeks Ladder */}
      {activeTab === 'chain' && (
        <Card className="bg-[#0B0E14] border-slate-800 overflow-hidden shadow-sm">
          {/* Table Header Bar */}
          <div className="bg-[#0E131F] px-4 py-2.5 border-b border-slate-800 flex items-center justify-between text-xs font-mono">
            <div className="flex items-center space-x-4">
              <span className="text-emerald-400 font-bold uppercase tracking-wider">CALLS (CE)</span>
              <span className="text-slate-500">•</span>
              <span className="text-slate-400">Total OI: <strong className="text-slate-200">{fmtQty(chainData?.total_call_oi)}</strong></span>
              <span className="text-slate-400">Vol: <strong className="text-slate-200">{fmtQty(chainData?.total_call_volume)}</strong></span>
            </div>

            <div className="text-cyan-400 font-bold text-center">
              STRIKE LADDER ({filteredChainRows.length} Strikes)
            </div>

            <div className="flex items-center space-x-4">
              <span className="text-slate-400">Vol: <strong className="text-slate-200">{fmtQty(chainData?.total_put_volume)}</strong></span>
              <span className="text-slate-400">Total OI: <strong className="text-slate-200">{fmtQty(chainData?.total_put_oi)}</strong></span>
              <span className="text-slate-500">•</span>
              <span className="text-rose-400 font-bold uppercase tracking-wider">PUTS (PE)</span>
            </div>
          </div>

          {/* Options Chain Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono border-collapse">
              <thead>
                <tr className="bg-slate-900/90 text-[11px] text-slate-400 border-b border-slate-800 uppercase">
                  {/* Calls Columns */}
                  {showGreeks && <th className="py-2 px-2 text-center text-cyan-400">Delta</th>}
                  {showGreeks && <th className="py-2 px-2 text-center text-cyan-400">Theta</th>}
                  {showGreeks && <th className="py-2 px-2 text-center text-cyan-400">IV%</th>}
                  <th className="py-2 px-2 text-right">Volume</th>
                  <th className="py-2 px-2 text-right">Chg OI</th>
                  <th className="py-2 px-2 text-right">OI</th>
                  {showBidAsk && <th className="py-2 px-2 text-right text-slate-500">Bid/Ask</th>}
                  <th className="py-2 px-3 text-right text-white">Call LTP</th>

                  {/* Strike Column */}
                  <th className="py-2 px-4 text-center bg-slate-900 text-amber-300 font-bold border-x border-slate-800">
                    Strike Price
                  </th>

                  {/* Puts Columns */}
                  <th className="py-2 px-3 text-left text-white">Put LTP</th>
                  {showBidAsk && <th className="py-2 px-2 text-left text-slate-500">Bid/Ask</th>}
                  <th className="py-2 px-2 text-left">OI</th>
                  <th className="py-2 px-2 text-left">Chg OI</th>
                  <th className="py-2 px-2 text-left">Volume</th>
                  {showGreeks && <th className="py-2 px-2 text-center text-purple-400">IV%</th>}
                  {showGreeks && <th className="py-2 px-2 text-center text-purple-400">Theta</th>}
                  {showGreeks && <th className="py-2 px-2 text-center text-purple-400">Delta</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {filteredChainRows.map((row: OptionChainRow) => {
                  const call: OptionStrikeItem = row.call
                  const put: OptionStrikeItem = row.put
                  const isATM = row.is_atm
                  const isCallITM = call.moneyness === 'ITM'
                  const isPutITM = put.moneyness === 'ITM'

                  return (
                    <tr
                      key={row.strike}
                      className={`transition-colors ${
                        isATM
                          ? 'bg-blue-950/40 border-y-2 border-cyan-500/80 font-semibold'
                          : 'hover:bg-slate-900/60'
                      }`}
                    >
                      {/* Calls Side */}
                      {showGreeks && (
                        <td className={`py-2 px-2 text-center ${isCallITM ? 'bg-amber-950/15' : ''}`}>
                          {call.delta !== undefined && call.delta !== null ? call.delta.toFixed(2) : '—'}
                        </td>
                      )}
                      {showGreeks && (
                        <td className={`py-2 px-2 text-center text-slate-400 ${isCallITM ? 'bg-amber-950/15' : ''}`}>
                          {call.theta !== undefined && call.theta !== null ? call.theta.toFixed(1) : '—'}
                        </td>
                      )}
                      {showGreeks && (
                        <td className={`py-2 px-2 text-center text-slate-300 ${isCallITM ? 'bg-amber-950/15' : ''}`}>
                          {call.iv !== undefined && call.iv !== null ? `${call.iv.toFixed(1)}%` : '—'}
                        </td>
                      )}
                      <td className={`py-2 px-2 text-right text-slate-400 ${isCallITM ? 'bg-amber-950/15' : ''}`}>
                        {fmtQty(call.volume)}
                      </td>
                      <td className={`py-2 px-2 text-right ${isCallITM ? 'bg-amber-950/15' : ''} ${
                        call.change_oi >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}>
                        {call.change_oi >= 0 ? '+' : ''}{fmtQty(call.change_oi)}
                      </td>
                      <td className={`py-2 px-2 text-right font-medium text-slate-200 ${isCallITM ? 'bg-amber-950/15' : ''}`}>
                        {fmtQty(call.open_interest)}
                      </td>
                      {showBidAsk && (
                        <td className={`py-2 px-2 text-right text-[10px] text-slate-500 ${isCallITM ? 'bg-amber-950/15' : ''}`}>
                          {call.bid_price?.toFixed(1) ?? '—'}/{call.ask_price?.toFixed(1) ?? '—'}
                        </td>
                      )}
                      <td className={`py-2 px-3 text-right font-bold text-emerald-400 ${isCallITM ? 'bg-amber-950/20' : ''}`}>
                        <div className="flex items-center justify-end space-x-1.5">
                          {call.buildup !== 'NEUTRAL' && renderBuildupBadge(call.buildup)}
                          <span>{call.ltp.toFixed(2)}</span>
                        </div>
                      </td>

                      {/* Center Strike */}
                      <td className={`py-2 px-4 text-center font-bold font-mono border-x border-slate-800 ${
                        isATM
                          ? 'bg-blue-600 text-white shadow-sm ring-1 ring-cyan-300'
                          : 'bg-slate-900 text-amber-200'
                      }`}>
                        <div className="flex items-center justify-center space-x-1.5">
                          <span>{row.strike.toFixed(0)}</span>
                          {isATM && (
                            <span className="px-1 py-0.2 rounded text-[9px] bg-cyan-400 text-slate-950 font-black uppercase">
                              ATM
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Puts Side */}
                      <td className={`py-2 px-3 text-left font-bold text-rose-400 ${isPutITM ? 'bg-amber-950/20' : ''}`}>
                        <div className="flex items-center justify-start space-x-1.5">
                          <span>{put.ltp.toFixed(2)}</span>
                          {put.buildup !== 'NEUTRAL' && renderBuildupBadge(put.buildup)}
                        </div>
                      </td>
                      {showBidAsk && (
                        <td className={`py-2 px-2 text-left text-[10px] text-slate-500 ${isPutITM ? 'bg-amber-950/15' : ''}`}>
                          {put.bid_price?.toFixed(1) ?? '—'}/{put.ask_price?.toFixed(1) ?? '—'}
                        </td>
                      )}
                      <td className={`py-2 px-2 text-left font-medium text-slate-200 ${isPutITM ? 'bg-amber-950/15' : ''}`}>
                        {fmtQty(put.open_interest)}
                      </td>
                      <td className={`py-2 px-2 text-left ${isPutITM ? 'bg-amber-950/15' : ''} ${
                        put.change_oi >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}>
                        {put.change_oi >= 0 ? '+' : ''}{fmtQty(put.change_oi)}
                      </td>
                      <td className={`py-2 px-2 text-left text-slate-400 ${isPutITM ? 'bg-amber-950/15' : ''}`}>
                        {fmtQty(put.volume)}
                      </td>
                      {showGreeks && (
                        <td className={`py-2 px-2 text-center text-slate-300 ${isPutITM ? 'bg-amber-950/15' : ''}`}>
                          {put.iv !== undefined && put.iv !== null ? `${put.iv.toFixed(1)}%` : '—'}
                        </td>
                      )}
                      {showGreeks && (
                        <td className={`py-2 px-2 text-center text-slate-400 ${isPutITM ? 'bg-amber-950/15' : ''}`}>
                          {put.theta !== undefined && put.theta !== null ? put.theta.toFixed(1) : '—'}
                        </td>
                      )}
                      {showGreeks && (
                        <td className={`py-2 px-2 text-center ${isPutITM ? 'bg-amber-950/15' : ''}`}>
                          {put.delta !== undefined && put.delta !== null ? put.delta.toFixed(2) : '—'}
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Table Legend */}
          <div className="bg-[#0E131F] px-4 py-2 border-t border-slate-800 flex flex-wrap items-center justify-between text-[11px] font-mono text-slate-400">
            <div className="flex items-center space-x-4">
              <span className="flex items-center space-x-1">
                <span className="w-2.5 h-2.5 rounded bg-amber-500/20 border border-amber-500/40 inline-block" />
                <span>In-The-Money (ITM) Shading</span>
              </span>
              <span className="flex items-center space-x-1">
                <span className="w-2.5 h-2.5 rounded bg-blue-600 inline-block" />
                <span>At-The-Money (ATM) Highlight</span>
              </span>
            </div>
            <div>
              Settlement: <strong className="text-slate-200">{chainData?.settlement_type || 'CASH_SETTLED'}</strong> • European (CE/PE)
            </div>
          </div>
        </Card>
      )}

      {/* 6. TAB 2: Open Interest & Max Pain */}
      {activeTab === 'oi_maxpain' && (
        <div className="space-y-6">
          {/* Top Row: OI Bar Chart & Buildup Breakdown */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* OI Comparison Chart across strikes */}
            <Card className="lg:col-span-2 bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <Layers className="w-4 h-4 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Open Interest Distribution Across Strikes</h2>
                </div>
                <div className="flex items-center space-x-4 text-xs font-mono">
                  <span className="flex items-center text-emerald-400">
                    <span className="w-2.5 h-2.5 rounded bg-emerald-500 mr-1.5" />
                    Call OI (Resistance)
                  </span>
                  <span className="flex items-center text-rose-400">
                    <span className="w-2.5 h-2.5 rounded bg-rose-500 mr-1.5" />
                    Put OI (Support)
                  </span>
                </div>
              </div>

              {/* Horizontal Dual Bar Visualizer */}
              <div className="space-y-1.5 max-h-[460px] overflow-y-auto pr-2 font-mono text-xs">
                {oiAnalysis?.strikes_oi?.map(item => {
                  const isCallWall = item.strike === oiAnalysis.call_wall_strike
                  const isPutWall = item.strike === oiAnalysis.put_wall_strike
                  const maxOI = Math.max(oiAnalysis.call_wall_oi, oiAnalysis.put_wall_oi, 1)

                  const callWidthPct = Math.min(100, (item.call_oi / maxOI) * 100)
                  const putWidthPct = Math.min(100, (item.put_oi / maxOI) * 100)

                  return (
                    <div key={item.strike} className="flex items-center gap-2 hover:bg-slate-900/60 p-1 rounded">
                      {/* Call Bar (Left) */}
                      <div className="flex-1 flex justify-end items-center space-x-1.5">
                        {isCallWall && (
                          <span className="px-1.5 py-0.2 rounded text-[9px] bg-rose-500/20 text-rose-300 font-bold border border-rose-500/30">
                            WALL
                          </span>
                        )}
                        <span className="text-[10px] text-slate-400">{fmtQty(item.call_oi)}</span>
                        <div className="w-32 bg-slate-900 rounded-full h-2 overflow-hidden flex justify-end">
                          <div
                            className={`h-full ${isCallWall ? 'bg-rose-400' : 'bg-emerald-500/80'}`}
                            style={{ width: `${callWidthPct}%` }}
                          />
                        </div>
                      </div>

                      {/* Strike (Center) */}
                      <div className={`w-20 text-center py-0.5 rounded font-bold text-xs ${
                        item.strike === chainData?.atm_strike
                          ? 'bg-blue-600 text-white shadow-sm'
                          : 'bg-slate-900 text-slate-200 border border-slate-800'
                      }`}>
                        {item.strike.toFixed(0)}
                      </div>

                      {/* Put Bar (Right) */}
                      <div className="flex-1 flex items-center space-x-1.5">
                        <div className="w-32 bg-slate-900 rounded-full h-2 overflow-hidden">
                          <div
                            className={`h-full ${isPutWall ? 'bg-emerald-400' : 'bg-rose-500/80'}`}
                            style={{ width: `${putWidthPct}%` }}
                          />
                        </div>
                        <span className="text-[10px] text-slate-400">{fmtQty(item.put_oi)}</span>
                        {isPutWall && (
                          <span className="px-1.5 py-0.2 rounded text-[9px] bg-emerald-500/20 text-emerald-300 font-bold border border-emerald-500/30">
                            WALL
                          </span>
                        )}
                      </div>
                    </div>
                  )
                })}
              </div>
            </Card>

            {/* Buildup Classification Breakdown */}
            <Card className="bg-[#0E131F] border-slate-800 p-5 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                  <div className="flex items-center space-x-2">
                    <Scale className="w-4 h-4 text-purple-400" />
                    <h2 className="text-sm font-semibold text-slate-100">OI Buildup Summary</h2>
                  </div>
                  <span className="text-[11px] font-mono text-cyan-400">
                    Conc: {oiAnalysis?.oi_concentration_top3_pct?.toFixed(1) ?? '21.5'}% Top-3
                  </span>
                </div>

                <div className="space-y-3 font-mono text-xs">
                  <div className="bg-slate-900/80 p-3 rounded border border-slate-800 flex justify-between items-center">
                    <div>
                      <span className="text-emerald-400 font-bold block">Long Buildup</span>
                      <span className="text-[10px] text-slate-500">Price ↑ • OI ↑</span>
                    </div>
                    <span className="text-lg font-bold text-emerald-400">{oiAnalysis?.buildup_summary?.LONG_BUILDUP ?? 0}</span>
                  </div>

                  <div className="bg-slate-900/80 p-3 rounded border border-slate-800 flex justify-between items-center">
                    <div>
                      <span className="text-rose-400 font-bold block">Short Buildup</span>
                      <span className="text-[10px] text-slate-500">Price ↓ • OI ↑</span>
                    </div>
                    <span className="text-lg font-bold text-rose-400">{oiAnalysis?.buildup_summary?.SHORT_BUILDUP ?? 0}</span>
                  </div>

                  <div className="bg-slate-900/80 p-3 rounded border border-slate-800 flex justify-between items-center">
                    <div>
                      <span className="text-cyan-400 font-bold block">Short Covering</span>
                      <span className="text-[10px] text-slate-500">Price ↑ • OI ↓</span>
                    </div>
                    <span className="text-lg font-bold text-cyan-400">{oiAnalysis?.buildup_summary?.SHORT_COVERING ?? 0}</span>
                  </div>

                  <div className="bg-slate-900/80 p-3 rounded border border-slate-800 flex justify-between items-center">
                    <div>
                      <span className="text-amber-400 font-bold block">Long Unwinding</span>
                      <span className="text-[10px] text-slate-500">Price ↓ • OI ↓</span>
                    </div>
                    <span className="text-lg font-bold text-amber-400">{oiAnalysis?.buildup_summary?.LONG_UNWINDING ?? 0}</span>
                  </div>
                </div>
              </div>

              <div className="bg-slate-900/40 border border-slate-800 rounded p-2.5 text-[11px] text-slate-400 leading-relaxed mt-4">
                <Info className="w-3.5 h-3.5 inline mr-1 text-slate-500" />
                OI walls act as statistical support (Put Wall) and resistance (Call Wall) where market makers have maximum written risk exposure.
              </div>
            </Card>
          </div>

          {/* Max Pain Payout Table & Model Details */}
          <Card className="bg-[#0E131F] border-slate-800 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
              <div className="flex items-center space-x-2">
                <Flame className="w-4 h-4 text-amber-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Max Pain Settlement Payout Distribution
                </h2>
              </div>
              <div className="text-xs font-mono text-amber-300">
                Max Pain Target Strike: <strong>{maxPainData?.max_pain_strike?.toFixed(0)}</strong>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 text-[11px] uppercase">
                    <th className="py-2 px-3 text-left">Assumed Expiry Strike</th>
                    <th className="py-2 px-3 text-right">Call ITM Contracts</th>
                    <th className="py-2 px-3 text-right">Call Writer Loss (₹ Cr)</th>
                    <th className="py-2 px-3 text-right">Put ITM Contracts</th>
                    <th className="py-2 px-3 text-right">Put Writer Loss (₹ Cr)</th>
                    <th className="py-2 px-3 text-right text-amber-300">Total Aggregate Loss (₹ Cr)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-300">
                  {maxPainData?.payout_table?.slice(0, 15).map(item => {
                    const isMaxPain = item.strike === maxPainData.max_pain_strike
                    return (
                      <tr
                        key={item.strike}
                        className={`transition-colors ${
                          isMaxPain ? 'bg-amber-950/30 font-bold border-l-2 border-amber-400' : 'hover:bg-slate-900/50'
                        }`}
                      >
                        <td className="py-2 px-3 text-slate-200">
                          {item.strike.toFixed(0)} {isMaxPain && <span className="text-amber-400 ml-1">★ MAX PAIN</span>}
                        </td>
                        <td className="py-2 px-3 text-right text-slate-400">{fmtQty(item.call_contracts_itm)}</td>
                        <td className="py-2 px-3 text-right text-rose-400">₹{(item.call_loss / 10000000).toFixed(1)}</td>
                        <td className="py-2 px-3 text-right text-slate-400">{fmtQty(item.put_contracts_itm)}</td>
                        <td className="py-2 px-3 text-right text-rose-400">₹{(item.put_loss / 10000000).toFixed(1)}</td>
                        <td className={`py-2 px-3 text-right font-bold ${isMaxPain ? 'text-amber-300' : 'text-slate-100'}`}>
                          ₹{(item.total_loss / 10000000).toFixed(1)}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            <div className="mt-4 text-xs font-mono text-slate-400 bg-slate-900/40 p-3 rounded border border-slate-800">
              <span className="font-bold text-slate-300">THEORETICAL METHODOLOGY:</span> {maxPainData?.methodology}
            </div>
          </Card>
        </div>
      )}

      {/* 7. TAB 3: IV Skew & Multi-Expiry Analytics */}
      {activeTab === 'iv_expiry' && (
        <div className="space-y-6">
          {/* Top Row: IV Skew & Multi-Expiry Comparison */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* IV Skew Smile Curve */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <TrendingUp className="w-4 h-4 text-purple-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Implied Volatility (IV) Smile Curve</h2>
                </div>
                <div className="text-xs font-mono text-purple-300">
                  ATM IV: <strong>{ivAnalysis?.atm_iv?.toFixed(1)}%</strong>
                </div>
              </div>

              {/* Crisp SVG IV Skew Line */}
              <div className="w-full h-56 bg-[#0B0E14] rounded border border-slate-800 p-3 relative overflow-hidden flex flex-col justify-between">
                <div className="flex justify-between text-[10px] font-mono text-slate-500 border-b border-slate-800/60 pb-1">
                  <span>OTM Puts (High IV)</span>
                  <span>ATM Strike ({ivAnalysis?.atm_strike})</span>
                  <span>OTM Calls (Low IV)</span>
                </div>

                <div className="flex-1 w-full relative py-2">
                  <svg className="w-full h-full" preserveAspectRatio="none" viewBox="0 0 100 100">
                    {/* Grid line */}
                    <line x1="0" y1="50" x2="100" y2="50" stroke="#334155" strokeDasharray="2" strokeWidth="0.5" />

                    {/* Skew Smile Polyline */}
                    {ivAnalysis?.skew_curve && ivAnalysis.skew_curve.length > 0 && (
                      <polyline
                        fill="none"
                        stroke="#A855F7"
                        strokeWidth="2"
                        points={ivAnalysis.skew_curve.map((pt, idx, arr) => {
                          const x = (idx / (arr.length - 1 || 1)) * 100
                          // Map IV (approx 10% to 25%) into SVG Y (100 to 0)
                          const iv = pt.call_iv ?? pt.put_iv ?? 15
                          const y = Math.max(5, Math.min(95, 100 - ((iv - 10) / 15) * 100))
                          return `${x.toFixed(1)},${y.toFixed(1)}`
                        }).join(' ')}
                      />
                    )}
                  </svg>
                </div>

                <div className="flex justify-between items-center text-[11px] font-mono text-slate-400 pt-1 border-t border-slate-800/60">
                  <span>IV Skew: <strong className="text-white">{ivAnalysis?.iv_skew} pts</strong></span>
                  <span>IV Percentile: <strong className="text-cyan-400">{ivAnalysis?.iv_percentile?.toFixed(0)}%</strong></span>
                  <span>Normal Vol Skew Structure</span>
                </div>
              </div>
            </Card>

            {/* Upcoming Tuesday Expiry Cycles */}
            <Card className="bg-[#0E131F] border-slate-800 p-5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
                <div className="flex items-center space-x-2">
                  <Calendar className="w-4 h-4 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Upcoming Expiry Cycles Comparison</h2>
                </div>
                <Badge variant="outline" className="text-[10px] text-cyan-400">
                  {expiryAnalysis?.calendar_convention || 'TUESDAY EXPIRIES'}
                </Badge>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400 text-[11px] uppercase">
                      <th className="py-2 px-2 text-left">Expiry Date</th>
                      <th className="py-2 px-2 text-center">DTE</th>
                      <th className="py-2 px-2 text-right">PCR OI</th>
                      <th className="py-2 px-2 text-right">Max Pain</th>
                      <th className="py-2 px-2 text-right">ATM IV</th>
                      <th className="py-2 px-2 text-right">Total OI</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 text-slate-300">
                    {expiryAnalysis?.expiries?.map(exp => (
                      <tr key={exp.expiry} className="hover:bg-slate-900/50">
                        <td className="py-2.5 px-2 font-bold text-white">
                          {new Date(exp.expiry).toLocaleDateString('en-IN', {
                            day: '2-digit',
                            month: 'short',
                            year: 'numeric',
                          })}
                        </td>
                        <td className="py-2.5 px-2 text-center text-cyan-400 font-semibold">{exp.days_to_expiry.toFixed(1)}d</td>
                        <td className="py-2.5 px-2 text-right text-emerald-400">{exp.pcr_oi?.toFixed(2) ?? '1.00'}</td>
                        <td className="py-2.5 px-2 text-right text-amber-300 font-semibold">{exp.max_pain.toFixed(0)}</td>
                        <td className="py-2.5 px-2 text-right text-purple-400">{exp.atm_iv.toFixed(1)}%</td>
                        <td className="py-2.5 px-2 text-right text-slate-400">{fmtQty(exp.total_call_oi + exp.total_put_oi)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-4 text-[11px] font-mono text-slate-400 bg-slate-900/40 p-2.5 rounded border border-slate-800">
                Multi-expiry analytics compare open interest build-up across weekly cycles to identify institutional rollover activity.
              </div>
            </Card>
          </div>

          {/* Contract Specifications & Settlement Rules */}
          <Card className="bg-[#0E131F] border-slate-800 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
              <div className="flex items-center space-x-2">
                <Building className="w-4 h-4 text-blue-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Derivative Contract Specifications & Settlement Rules
                </h2>
              </div>
              <span className="text-xs font-mono text-slate-400">
                Source: {chainData?.spec_source || 'CONFIGURABLE_SYNTHETIC'}
              </span>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 font-mono text-xs">
              <div className="bg-slate-900/80 p-3 rounded border border-slate-800">
                <span className="text-[10px] text-slate-500 uppercase block">Settlement Mechanism</span>
                <span className={`text-sm font-bold block mt-0.5 ${
                  chainData?.settlement_type === 'CASH_SETTLED' ? 'text-emerald-400' : 'text-amber-400'
                }`}>
                  {chainData?.settlement_type || 'CASH_SETTLED'}
                </span>
                <span className="text-[10px] text-slate-500">
                  {chainData?.settlement_type === 'CASH_SETTLED' ? 'Cash difference vs Index final' : 'Physical delivery of equity shares'}
                </span>
              </div>

              <div className="bg-slate-900/80 p-3 rounded border border-slate-800">
                <span className="text-[10px] text-slate-500 uppercase block">Lot Size</span>
                <span className="text-sm font-bold text-white block mt-0.5">
                  {chainData?.lot_size ?? 25} Units / Contract
                </span>
                <span className="text-[10px] text-slate-500">
                  Tick Size: ₹{chainData?.tick_size ?? 0.05}
                </span>
              </div>

              <div className="bg-slate-900/80 p-3 rounded border border-slate-800">
                <span className="text-[10px] text-slate-500 uppercase block">Exercise Style</span>
                <span className="text-sm font-bold text-cyan-400 block mt-0.5">
                  European (CE / PE)
                </span>
                <span className="text-[10px] text-slate-500">
                  Exercisable only at expiration
                </span>
              </div>

              <div className="bg-slate-900/80 p-3 rounded border border-slate-800">
                <span className="text-[10px] text-slate-500 uppercase block">Freeze Quantity</span>
                <span className="text-sm font-bold text-slate-200 block mt-0.5">
                  {chainData?.freeze_quantity ? `${chainData.freeze_quantity.toLocaleString()} Units` : 'No Freeze Cap'}
                </span>
                <span className="text-[10px] text-slate-500">
                  Maximum single order limit
                </span>
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* 8. Mandatory Heuristic & Regulatory Disclaimer Banner */}
      <div className="bg-amber-950/20 border border-amber-900/40 rounded-lg p-3.5 flex items-start space-x-3 text-xs text-amber-300/90 font-mono">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-amber-300 font-semibold">DATA PROVENANCE & SETTLEMENT NOTICE:</strong> All options chain quotes, Greeks sensitivities, and open interest quantities are generated by the local synthetic options engine utilizing the Black-Scholes European pricing model. They represent simulated educational models rather than live exchange-cleared prices. Broker integration is inactive (`SIMULATED_NO_BROKER`).
        </div>
      </div>
    </div>
  )
}
