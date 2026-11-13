import React, { useState, useEffect, useCallback } from 'react'
import {
  Globe,
  RefreshCw,
  TrendingUp,
  TrendingDown,
  ShieldAlert,
  AlertTriangle,
  Compass,
  ArrowUpRight,
  ArrowDownRight,
  DollarSign,
  Activity,
  Database,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import type {
  GlobalMarketSummaryResponse,
  GlobalCueResponse,
  FlowSummaryResponse,
  FlowsListResponse,
  GlobalSystemStatusResponse,
  GlobalMarketSummaryItem,
  InstitutionalFlowItem,
} from '@/types/globalMarket'

type ActiveTab = 'cues' | 'flows'

export const GlobalCues: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ActiveTab>('cues')

  // Data states
  const [marketSummary, setMarketSummary] = useState<GlobalMarketSummaryResponse | null>(null)
  const [cuesData, setCuesData] = useState<GlobalCueResponse | null>(null)
  const [flowSummary, setFlowSummary] = useState<FlowSummaryResponse | null>(null)
  const [flowHistory, setFlowHistory] = useState<FlowsListResponse | null>(null)
  const [systemStatus, setSystemStatus] = useState<GlobalSystemStatusResponse | null>(null)

  // Flow history pagination & segment
  const [flowPage, setFlowPage] = useState<number>(1)
  const [marketSegment, setMarketSegment] = useState<string>('CASH')

  // Operational states
  const [loading, setLoading] = useState<boolean>(true)
  const [syncing, setSyncing] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  // 1. Fetch Global Summary
  const fetchSummary = useCallback(async () => {
    try {
      const resp = await apiClient.get<GlobalMarketSummaryResponse>('/global/summary')
      setMarketSummary(resp.data)
    } catch (err) {
      console.error('Failed to load global market summary:', err)
    }
  }, [])

  // 2. Fetch Global Cues
  const fetchCues = useCallback(async () => {
    try {
      const resp = await apiClient.get<GlobalCueResponse>('/global/cues')
      setCuesData(resp.data)
    } catch (err) {
      console.error('Failed to load global cues:', err)
    }
  }, [])

  // 3. Fetch Flow Summary
  const fetchFlowSummary = useCallback(async (segment: string) => {
    try {
      const resp = await apiClient.get<FlowSummaryResponse>('/flows/summary', {
        params: { market_segment: segment },
      })
      setFlowSummary(resp.data)
    } catch (err) {
      console.error('Failed to load flow summary:', err)
    }
  }, [])

  // 4. Fetch Flow History
  const fetchFlowHistory = useCallback(async (page: number, segment: string) => {
    try {
      const resp = await apiClient.get<FlowsListResponse>('/flows/history', {
        params: { page, page_size: 15, market_segment: segment },
      })
      setFlowHistory(resp.data)
    } catch (err) {
      console.error('Failed to load flow history:', err)
    }
  }, [])

  // 5. Fetch System Status
  const fetchStatus = useCallback(async () => {
    try {
      const resp = await apiClient.get<GlobalSystemStatusResponse>('/global/status')
      setSystemStatus(resp.data)
    } catch (err) {
      console.error('Failed to load global system status:', err)
    }
  }, [])

  // Master Loader
  const loadAllData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      await Promise.all([
        fetchSummary(),
        fetchCues(),
        fetchFlowSummary(marketSegment),
        fetchFlowHistory(flowPage, marketSegment),
        fetchStatus(),
      ])
    } catch (err: unknown) {
      console.error('Error loading global cues data:', err)
      setError('Encountered an issue loading global market context.')
    } finally {
      setLoading(false)
    }
  }, [fetchSummary, fetchCues, fetchFlowSummary, fetchFlowHistory, fetchStatus, marketSegment, flowPage])

  useEffect(() => {
    loadAllData()
  }, [loadAllData])

  // Manual Trigger Sync
  const handleSyncAll = async () => {
    setSyncing(true)
    try {
      await apiClient.post('/global/sync')
      await loadAllData()
    } catch (err) {
      console.error('Failed to trigger global sync:', err)
    } finally {
      setSyncing(false)
    }
  }

  // Formatting helpers
  const fmtCurrency = (val?: number | null) => {
    if (val === undefined || val === null || isNaN(val)) return '—'
    const sign = val > 0 ? '+' : ''
    return `${sign}₹${val.toLocaleString('en-IN', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} Cr`
  }

  const renderFreshnessBadge = (freshness: string, statusLabel: string) => {
    if (statusLabel === 'LICENSE_REQUIRED') {
      return <span className="px-1.5 py-0.2 rounded text-[10px] font-mono bg-purple-500/20 text-purple-300 font-semibold border border-purple-500/30">LICENSE REQUIRED</span>
    }
    switch (freshness) {
      case 'FRESH':
        return <span className="px-1.5 py-0.2 rounded text-[10px] font-mono bg-emerald-500/15 text-emerald-400 font-semibold">LIVE</span>
      case 'DELAYED':
        return <span className="px-1.5 py-0.2 rounded text-[10px] font-mono bg-amber-500/15 text-amber-300 font-semibold">DELAYED</span>
      default:
        return <span className="px-1.5 py-0.2 rounded text-[10px] font-mono bg-rose-500/15 text-rose-300 font-semibold">STALE</span>
    }
  }

  const renderAssetCard = (item: GlobalMarketSummaryItem) => {
    const isUp = (item.change ?? 0) >= 0
    return (
      <div key={item.symbol} className="bg-slate-900/80 border border-slate-800 p-3 rounded-lg flex flex-col justify-between hover:border-slate-700 transition-colors">
        <div className="flex items-center justify-between mb-1.5">
          <span className="font-bold text-white text-xs font-mono">{item.display_name}</span>
          {renderFreshnessBadge(item.freshness, item.status_label)}
        </div>
        <div className="flex items-baseline justify-between mt-1">
          <span className="text-base font-bold font-mono text-slate-100">
            {item.price !== undefined && item.price !== null ? item.price.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '—'}
          </span>
          {item.change !== undefined && item.change !== null && (
            <span className={`text-xs font-mono flex items-center ${isUp ? 'text-emerald-400' : 'text-rose-400'}`}>
              {isUp ? <ArrowUpRight className="w-3.5 h-3.5 mr-0.5" /> : <ArrowDownRight className="w-3.5 h-3.5 mr-0.5" />}
              {isUp ? '+' : ''}{item.change.toFixed(2)} ({isUp ? '+' : ''}{item.change_pct?.toFixed(2)}%)
            </span>
          )}
        </div>
        <div className="flex items-center justify-between text-[10px] font-mono text-slate-500 mt-2 pt-1.5 border-t border-slate-800/60">
          <span>{item.data_source}</span>
          <span>{item.is_simulated ? 'SIMULATED' : 'PERMITTED FEED'}</span>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6 max-w-[1720px] mx-auto pb-12">
      {/* 1. Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyan-400 uppercase tracking-wider mb-1">
            <Globe className="w-3.5 h-3.5" />
            <span>Modules 10 & 11 / Global Intelligence & Institutional Flows</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-100 flex items-center space-x-3">
            <span>Global Market Cues & FII/DII Flows</span>
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            US indices, commodities, currency pressure, volatility environment, and official EOD institutional cash flow tracking
          </p>
        </div>

        {/* Provenance & Action Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse" />
            PROVENANCE: MIXED
          </span>
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-slate-800/80 border border-slate-700 text-slate-300 text-xs font-mono">
            BROKER: SIMULATED_NO_BROKER
          </span>
          <Button
            variant="primary"
            size="sm"
            onClick={handleSyncAll}
            disabled={syncing || loading}
            className="text-xs h-8"
          >
            <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${syncing ? 'animate-spin' : ''}`} />
            Sync All Feeds
          </Button>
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

      {/* 2. Hero Global Context & Institutional Metrics Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {/* Risk Environment */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Risk Environment</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className={`text-xl font-bold font-mono ${
              cuesData?.risk_environment === 'RISK_ON'
                ? 'text-emerald-400'
                : cuesData?.risk_environment === 'RISK_OFF'
                ? 'text-rose-400'
                : 'text-amber-400'
            }`}>
              {cuesData?.risk_environment || 'MIXED'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Conviction: {Math.round((cuesData?.confidence_score ?? 0.5) * 100)}%
          </div>
        </Card>

        {/* External Directional Bias */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">External Indian Bias</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className={`text-xl font-bold font-mono ${
              cuesData?.external_bias === 'POSITIVE'
                ? 'text-emerald-400'
                : cuesData?.external_bias === 'NEGATIVE'
                ? 'text-rose-400'
                : 'text-amber-400'
            }`}>
              {cuesData?.external_bias || 'MIXED'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Macro Multi-Asset Synthesis
          </div>
        </Card>

        {/* Latest FII Net Flow */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Latest FII Net Flow</div>
          <div className={`text-lg font-bold font-mono mt-1 ${
            (flowSummary?.latest_fii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'
          }`}>
            {fmtCurrency(flowSummary?.latest_fii_net)}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Date: {flowSummary?.latest_trading_date || 'Latest EOD'}
          </div>
        </Card>

        {/* Latest DII Net Flow */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Latest DII Net Flow</div>
          <div className={`text-lg font-bold font-mono mt-1 ${
            (flowSummary?.latest_dii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'
          }`}>
            {fmtCurrency(flowSummary?.latest_dii_net)}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Domestic Institutional Cash
          </div>
        </Card>

        {/* Combined Net Flow */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Combined Net Flow</div>
          <div className={`text-lg font-bold font-mono mt-1 ${
            (flowSummary?.latest_combined_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'
          }`}>
            {fmtCurrency(flowSummary?.latest_combined_net)}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            FII + DII Net Total
          </div>
        </Card>

        {/* GIFT Nifty Status */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">GIFT Nifty Status</div>
          <div className="flex items-center space-x-1.5 mt-1">
            <span className="w-2 h-2 rounded-full bg-purple-400" />
            <span className="text-sm font-bold font-mono text-purple-300">
              {systemStatus?.gift_nifty_status || 'LICENSE_REQUIRED'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            NSE IX Licensed Feed
          </div>
        </Card>
      </div>

      {/* 3. Tab Navigation Strip */}
      <div className="flex border-b border-slate-800 space-x-6 text-sm font-medium">
        <button
          onClick={() => setActiveTab('cues')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'cues'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Globe className="w-4 h-4" />
          <span>Global Market Context & Cues</span>
        </button>

        <button
          onClick={() => setActiveTab('flows')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'flows'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <DollarSign className="w-4 h-4" />
          <span>FII / DII Institutional Flows</span>
        </button>
      </div>

      {/* 4. TAB 1: Global Market Context & Cues */}
      {activeTab === 'cues' && (
        <div className="space-y-6">
          {/* Asset Groups Grid */}
          <div className="space-y-4">
            {/* US Indices */}
            <div>
              <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 uppercase font-semibold mb-2">
                <Compass className="w-3.5 h-3.5 text-cyan-400" />
                <span>United States Major Indices</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {marketSummary?.us_indices?.map(renderAssetCard)}
              </div>
            </div>

            {/* Commodities & Volatility */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div>
                <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 uppercase font-semibold mb-2">
                  <Activity className="w-3.5 h-3.5 text-amber-400" />
                  <span>Energy & Commodities</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {marketSummary?.commodities?.map(renderAssetCard)}
                </div>
              </div>

              <div>
                <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 uppercase font-semibold mb-2">
                  <TrendingUp className="w-3.5 h-3.5 text-purple-400" />
                  <span>Volatility & Risk Gauges</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {marketSummary?.volatility?.map(renderAssetCard)}
                </div>
              </div>
            </div>

            {/* Currencies & GIFT Nifty */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div>
                <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 uppercase font-semibold mb-2">
                  <DollarSign className="w-3.5 h-3.5 text-emerald-400" />
                  <span>Currency Pressures (Forex)</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {marketSummary?.currencies?.map(renderAssetCard)}
                </div>
              </div>

              <div>
                <div className="flex items-center space-x-2 text-xs font-mono text-slate-400 uppercase font-semibold mb-2">
                  <Globe className="w-3.5 h-3.5 text-blue-400" />
                  <span>GIFT Nifty Benchmark</span>
                </div>
                {marketSummary?.gift_nifty && renderAssetCard(marketSummary.gift_nifty)}
              </div>
            </div>
          </div>

          {/* Global Cue Synthesis Card */}
          <Card className="bg-[#0E131F] border-slate-800 p-5">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
              <div className="flex items-center space-x-2">
                <Compass className="w-4 h-4 text-cyan-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Explainable Global Cue Synthesis & Cross-Asset Analysis
                </h2>
              </div>
              <span className={`px-2 py-0.5 rounded text-xs font-mono font-bold ${
                cuesData?.external_bias === 'POSITIVE'
                  ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                  : cuesData?.external_bias === 'NEGATIVE'
                  ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                  : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
              }`}>
                BIAS: {cuesData?.external_bias || 'MIXED'}
              </span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Supporting Observations */}
              <div>
                <h3 className="text-xs font-semibold text-emerald-400 uppercase font-mono mb-2 flex items-center">
                  <TrendingUp className="w-3.5 h-3.5 mr-1" />
                  Supporting Bullish / Favorable Drivers
                </h3>
                <div className="space-y-1.5 font-mono text-xs">
                  {cuesData?.supporting_observations?.map((obs, idx) => (
                    <div key={idx} className="bg-slate-900/60 p-2.5 rounded border border-slate-800/80 text-slate-300">
                      • {obs}
                    </div>
                  ))}
                  {(!cuesData?.supporting_observations || cuesData.supporting_observations.length === 0) && (
                    <div className="text-slate-500 text-xs py-2">No supporting drivers noted.</div>
                  )}
                </div>
              </div>

              {/* Conflicting Observations & Stale Warnings */}
              <div className="space-y-4">
                <div>
                  <h3 className="text-xs font-semibold text-rose-400 uppercase font-mono mb-2 flex items-center">
                    <TrendingDown className="w-3.5 h-3.5 mr-1" />
                    Conflicting / Drag Drivers
                  </h3>
                  <div className="space-y-1.5 font-mono text-xs">
                    {cuesData?.conflicting_observations?.map((obs, idx) => (
                      <div key={idx} className="bg-slate-900/60 p-2.5 rounded border border-slate-800/80 text-slate-300">
                        • {obs}
                      </div>
                    ))}
                    {(!cuesData?.conflicting_observations || cuesData.conflicting_observations.length === 0) && (
                      <div className="text-slate-500 text-xs py-2">No conflicting drags noted.</div>
                    )}
                  </div>
                </div>

                {/* Stale / Licensing Warnings */}
                {cuesData?.stale_warnings && cuesData.stale_warnings.length > 0 && (
                  <div className="bg-amber-950/20 border border-amber-900/40 rounded p-3 text-xs font-mono text-amber-300 space-y-1">
                    <div className="font-semibold flex items-center">
                      <AlertTriangle className="w-3.5 h-3.5 mr-1 text-amber-400" />
                      Data Source Freshness Warnings:
                    </div>
                    {cuesData.stale_warnings.map((w, idx) => (
                      <div key={idx} className="text-slate-400">• {w}</div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* 5. TAB 2: FII / DII Institutional Flows */}
      {activeTab === 'flows' && (
        <div className="space-y-6">
          {/* Cumulative Multi-Day Net Flow Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 font-mono">
            {/* 5-Day Cumulative */}
            <Card className="bg-[#0E131F] border-slate-800 p-4">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">5-Day Cumulative Cash Net</span>
              <div className="mt-2 space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-400">FII 5D Net:</span>
                  <span className={`font-bold ${(flowSummary?.cum_5d_fii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_5d_fii_net)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">DII 5D Net:</span>
                  <span className={`font-bold ${(flowSummary?.cum_5d_dii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_5d_dii_net)}
                  </span>
                </div>
                <div className="flex justify-between pt-1 border-t border-slate-800">
                  <span className="text-white font-semibold">Combined 5D:</span>
                  <span className={`font-bold ${(flowSummary?.cum_5d_combined_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_5d_combined_net)}
                  </span>
                </div>
              </div>
            </Card>

            {/* 10-Day Cumulative */}
            <Card className="bg-[#0E131F] border-slate-800 p-4">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">10-Day Cumulative Cash Net</span>
              <div className="mt-2 space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-400">FII 10D Net:</span>
                  <span className={`font-bold ${(flowSummary?.cum_10d_fii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_10d_fii_net)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">DII 10D Net:</span>
                  <span className={`font-bold ${(flowSummary?.cum_10d_dii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_10d_dii_net)}
                  </span>
                </div>
                <div className="flex justify-between pt-1 border-t border-slate-800">
                  <span className="text-white font-semibold">Combined 10D:</span>
                  <span className={`font-bold ${(flowSummary?.cum_10d_combined_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_10d_combined_net)}
                  </span>
                </div>
              </div>
            </Card>

            {/* 20-Day Cumulative & Divergence */}
            <Card className="bg-[#0E131F] border-slate-800 p-4">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">20-Day Cumulative & Divergence</span>
              <div className="mt-2 space-y-1.5 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-400">FII 20D Net:</span>
                  <span className={`font-bold ${(flowSummary?.cum_20d_fii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_20d_fii_net)}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">DII 20D Net:</span>
                  <span className={`font-bold ${(flowSummary?.cum_20d_dii_net ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                    {fmtCurrency(flowSummary?.cum_20d_dii_net)}
                  </span>
                </div>
                <div className="pt-1 border-t border-slate-800 text-[11px] text-cyan-300 font-sans truncate" title={flowSummary?.flow_divergence}>
                  {flowSummary?.flow_divergence || 'Institutional activity balanced'}
                </div>
              </div>
            </Card>
          </div>

          {/* Historical Cash Flow Table */}
          <Card className="bg-[#0E131F] border-slate-800 p-5">
            <div className="flex flex-wrap items-center justify-between border-b border-slate-800 pb-3 mb-4 gap-3">
              <div className="flex items-center space-x-2">
                <Database className="w-4 h-4 text-cyan-400" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Daily Official Institutional Cash Market Disclosures (₹ Crores)
                </h2>
              </div>

              {/* Segment Toggle */}
              <div className="flex items-center space-x-1 bg-slate-900 p-0.5 rounded border border-slate-800 text-xs font-mono">
                <button
                  onClick={() => setMarketSegment('CASH')}
                  className={`px-2.5 py-1 rounded transition-colors ${
                    marketSegment === 'CASH' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Cash Market
                </button>
                <button
                  onClick={() => setMarketSegment('DERIVATIVES')}
                  className={`px-2.5 py-1 rounded transition-colors ${
                    marketSegment === 'DERIVATIVES' ? 'bg-blue-600 text-white font-semibold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Derivatives
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 text-[11px] uppercase">
                    <th className="py-2.5 px-3 text-left">Trading Date</th>
                    <th className="py-2.5 px-3 text-right">FII Buy</th>
                    <th className="py-2.5 px-3 text-right">FII Sell</th>
                    <th className="py-2.5 px-3 text-right text-cyan-300">FII Net</th>
                    <th className="py-2.5 px-3 text-right">DII Buy</th>
                    <th className="py-2.5 px-3 text-right">DII Sell</th>
                    <th className="py-2.5 px-3 text-right text-purple-300">DII Net</th>
                    <th className="py-2.5 px-3 text-right text-white">Combined Net</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-300">
                  {flowHistory?.flows?.map((row: InstitutionalFlowItem) => (
                    <tr key={row.id} className="hover:bg-slate-900/50 transition-colors">
                      <td className="py-2.5 px-3 text-white font-semibold">{row.trading_date}</td>
                      <td className="py-2.5 px-3 text-right text-slate-400">₹{row.fii_buy_value.toFixed(1)}</td>
                      <td className="py-2.5 px-3 text-right text-slate-400">₹{row.fii_sell_value.toFixed(1)}</td>
                      <td className={`py-2.5 px-3 text-right font-bold ${row.fii_net_value >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {fmtCurrency(row.fii_net_value)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-400">₹{row.dii_buy_value.toFixed(1)}</td>
                      <td className="py-2.5 px-3 text-right text-slate-400">₹{row.dii_sell_value.toFixed(1)}</td>
                      <td className={`py-2.5 px-3 text-right font-bold ${row.dii_net_value >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {fmtCurrency(row.dii_net_value)}
                      </td>
                      <td className={`py-2.5 px-3 text-right font-bold ${row.combined_net_value >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                        {fmtCurrency(row.combined_net_value)}
                      </td>
                    </tr>
                  ))}
                  {(!flowHistory?.flows || flowHistory.flows.length === 0) && (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-500">
                        No institutional flow records available for this segment.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {flowHistory && flowHistory.total_records > 15 && (
              <div className="flex items-center justify-between mt-4 pt-3 border-t border-slate-800 text-xs font-mono text-slate-400">
                <span>Page {flowHistory.page} of {Math.ceil(flowHistory.total_records / flowHistory.page_size)}</span>
                <div className="space-x-2">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={flowHistory.page <= 1}
                    onClick={() => setFlowPage(prev => Math.max(1, prev - 1))}
                    className="text-xs h-7"
                  >
                    Previous
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={flowHistory.page >= Math.ceil(flowHistory.total_records / flowHistory.page_size)}
                    onClick={() => setFlowPage(prev => prev + 1)}
                    className="text-xs h-7"
                  >
                    Next
                  </Button>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* 6. Regulatory & Data Provenance Disclaimer */}
      <div className="bg-amber-950/20 border border-amber-900/40 rounded-lg p-3.5 flex items-start space-x-3 text-xs text-amber-300/90 font-mono">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-amber-300 font-semibold">DATA PROVENANCE & DISCLOSURE:</strong> Global market data is compiled from permitted live feeds, delayed quotes, and simulated fallback stubs. FII and DII numbers represent official exchange End-of-Day cash market disclosures and do not indicate intraday institutional execution. Upstox integration is disconnected (`SIMULATED_NO_BROKER`).
        </div>
      </div>
    </div>
  )
}
