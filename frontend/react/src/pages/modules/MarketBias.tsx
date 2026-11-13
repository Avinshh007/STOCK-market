import React, { useState, useEffect, useCallback } from 'react'
import {
  Compass,
  RefreshCw,
  TrendingUp,
  TrendingDown,
  ShieldAlert,
  AlertTriangle,
  Clock,
  CheckCircle2,
  XCircle,
  BarChart2,
  Target,
  Sliders,
  Scale,
  Zap,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import type {
  MarketBiasEvaluationResponse,
  BiasSystemStatusResponse,
  FactorResultItem,
  TimeframeBiasItem,
  MarketScenarioItem,
} from '@/types/marketBias'

type BiasTab = 'factors' | 'timeframes' | 'scenarios' | 'evidence'

const SUPPORTED_INDICES = ['NIFTY 50', 'BANK NIFTY', 'FINNIFTY']

export const MarketBias: React.FC = () => {
  const [selectedSymbol, setSelectedSymbol] = useState<string>('NIFTY 50')
  const [activeTab, setActiveTab] = useState<BiasTab>('factors')

  // Data states
  const [biasData, setBiasData] = useState<MarketBiasEvaluationResponse | null>(null)
  const [systemStatus, setSystemStatus] = useState<BiasSystemStatusResponse | null>(null)

  // Operational states
  const [loading, setLoading] = useState<boolean>(true)
  const [evaluating, setEvaluating] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  // Fetch Latest Bias
  const fetchBiasData = useCallback(
    async (symbol: string, force: boolean = false) => {
      try {
        setError(null)
        const resp = await apiClient.get<MarketBiasEvaluationResponse>('/bias/latest', {
          params: { symbol, force_refresh: force },
        })
        setBiasData(resp.data)
      } catch (err: unknown) {
        console.error('Failed to fetch market bias data:', err)
        setError('Failed to fetch multi-factor market bias evaluation.')
      }
    },
    []
  )

  // Fetch System Status
  const fetchSystemStatus = useCallback(async () => {
    try {
      const resp = await apiClient.get<BiasSystemStatusResponse>('/bias/status')
      setSystemStatus(resp.data)
    } catch (err) {
      console.warn('Failed to load bias system status:', err)
    }
  }, [])

  // Initial and on-symbol-change load
  useEffect(() => {
    let mounted = true
    const init = async () => {
      setLoading(true)
      await Promise.all([fetchBiasData(selectedSymbol), fetchSystemStatus()])
      if (mounted) setLoading(false)
    }
    init()
    return () => {
      mounted = false
    }
  }, [selectedSymbol, fetchBiasData, fetchSystemStatus])

  // Trigger on-demand fresh evaluation
  const handleTriggerEvaluation = async () => {
    try {
      setEvaluating(true)
      setError(null)
      const resp = await apiClient.post<MarketBiasEvaluationResponse>('/bias/evaluate', {
        symbol: selectedSymbol,
        timeframe: '15m',
      })
      setBiasData(resp.data)
      await fetchSystemStatus()
    } catch (err: unknown) {
      console.error('Failed to evaluate market bias:', err)
      setError('Evaluation calculation failed. Please check backend logs.')
    } finally {
      setEvaluating(false)
    }
  }

  // Format numbers
  const formatNum = (val: number | null | undefined, decimals: number = 2) => {
    if (val === null || val === undefined || isNaN(val)) return '—'
    return val.toLocaleString('en-IN', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  }

  // Score badge helper
  const getScoreColor = (score: number) => {
    if (score >= 20) return 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30'
    if (score <= -20) return 'text-rose-400 bg-rose-500/10 border-rose-500/30'
    return 'text-amber-400 bg-amber-500/10 border-amber-500/30'
  }

  const getScoreBarWidth = (score: number) => {
    // Score is -100 to +100. Normalize to 0 to 100 for gauge display
    const normalized = Math.min(100, Math.max(0, (score + 100) / 2))
    return `${normalized}%`
  }

  const getBiasBadgeVariant = (bias: string): 'success' | 'destructive' | 'neutral' => {
    const b = bias?.toUpperCase() || ''
    if (b.includes('BULLISH')) return 'success'
    if (b.includes('BEARISH')) return 'destructive'
    return 'neutral'
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* 1. Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border/40 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2 bg-primary/10 rounded-lg text-primary border border-primary/20">
              <Compass className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  Multi-Factor Market Bias Engine
                </h1>
                <Badge variant="outline" className="border-primary/40 text-primary text-xs">
                  Module 12
                </Badge>
                <Badge variant="warning" className="text-xs bg-amber-500/10 text-amber-400 border border-amber-500/30">
                  {biasData?.data_provenance || 'SIMULATED'}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                Multi-timeframe directional bias, factor contribution scoring, and conditional scenarios
              </p>
            </div>
          </div>
        </div>

        {/* Action Controls & Index Switcher */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Index Selector */}
          <div className="flex rounded-lg bg-card border border-border p-0.5">
            {SUPPORTED_INDICES.map((sym) => (
              <button
                key={sym}
                onClick={() => setSelectedSymbol(sym)}
                className={`px-3 py-1.5 text-xs font-semibold rounded transition-all ${
                  selectedSymbol === sym
                    ? 'bg-primary text-primary-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground hover:bg-muted/40'
                }`}
              >
                {sym}
              </button>
            ))}
          </div>

          {/* Quick Refresh */}
          <Button
            variant="outline"
            size="sm"
            onClick={() => fetchBiasData(selectedSymbol, true)}
            disabled={loading || evaluating}
            className="text-xs h-8 gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>

          {/* Run Fresh Evaluation */}
          <Button
            size="sm"
            onClick={handleTriggerEvaluation}
            disabled={loading || evaluating}
            className="text-xs h-8 gap-1.5 bg-emerald-600 hover:bg-emerald-500 text-white font-medium"
          >
            <Zap className={`w-3.5 h-3.5 ${evaluating ? 'animate-bounce' : ''}`} />
            {evaluating ? 'Evaluating...' : 'Re-Evaluate Bias'}
          </Button>
        </div>
      </div>

      {/* Mandatory Regulatory / Heuristic Disclaimer Banner */}
      <div className="bg-amber-950/20 border border-amber-500/30 rounded-lg p-3 text-xs text-amber-200/90 flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div className="leading-relaxed">
          <span className="font-semibold text-amber-300">NOTICE: </span>
          Multi-factor directional assessment is derived from deterministic heuristic rules synthesizing technicals, market structure, options positioning, and sentiment. It does not express empirical predictive accuracy and does not constitute financial advice or live order execution.
        </div>
      </div>

      {/* Error state alert */}
      {error && (
        <div className="bg-rose-950/30 border border-rose-500/40 rounded-lg p-3 text-xs text-rose-300 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-rose-400" />
            <span>{error}</span>
          </div>
          <Button variant="outline" size="sm" onClick={() => fetchBiasData(selectedSymbol, true)} className="h-6 text-[10px]">
            Retry
          </Button>
        </div>
      )}

      {/* 2. Hero Directional Bias Strip */}
      {biasData && (
        <Card className="p-5 bg-card/60 backdrop-blur border-border/70 relative overflow-hidden">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 items-center">
            {/* Primary Composite Directional Score */}
            <div className="space-y-2 border-b md:border-b-0 md:border-r border-border/40 pb-4 md:pb-0 pr-0 md:pr-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span className="font-medium uppercase tracking-wider">Composite Bias Score</span>
                <Badge variant={getBiasBadgeVariant(biasData.bias_classification)} className="text-[11px] font-bold">
                  {biasData.bias_classification}
                </Badge>
              </div>

              <div className="flex items-baseline gap-2">
                <span
                  className={`text-4xl font-extrabold font-mono tracking-tight ${
                    biasData.combined_score > 0
                      ? 'text-emerald-400'
                      : biasData.combined_score < 0
                      ? 'text-rose-400'
                      : 'text-muted-foreground'
                  }`}
                >
                  {biasData.combined_score > 0 ? `+${formatNum(biasData.combined_score, 1)}` : formatNum(biasData.combined_score, 1)}
                </span>
                <span className="text-xs text-muted-foreground font-mono">/ ±100</span>
              </div>

              {/* Score visual range bar */}
              <div className="space-y-1">
                <div className="h-2 w-full bg-muted/40 rounded-full overflow-hidden relative">
                  <div className="absolute left-1/2 top-0 bottom-0 w-0.5 bg-border z-10" />
                  <div
                    className={`h-full transition-all duration-500 rounded-full ${
                      biasData.combined_score >= 15
                        ? 'bg-emerald-500'
                        : biasData.combined_score <= -15
                        ? 'bg-rose-500'
                        : 'bg-amber-400'
                    }`}
                    style={{ width: getScoreBarWidth(biasData.combined_score) }}
                  />
                </div>
                <div className="flex justify-between text-[10px] text-muted-foreground font-mono">
                  <span>-100 BEARISH</span>
                  <span>0 NEUTRAL</span>
                  <span>+100 BULLISH</span>
                </div>
              </div>
            </div>

            {/* Heuristic Conviction & Factor Coverage */}
            <div className="space-y-2 border-b lg:border-b-0 lg:border-r border-border/40 pb-4 lg:pb-0 pr-0 lg:pr-4">
              <div className="flex items-center justify-between text-xs text-muted-foreground">
                <span className="font-medium uppercase tracking-wider">Heuristic Conviction</span>
                <span className="font-mono text-foreground font-bold">
                  {(biasData.heuristic_conviction * 100).toFixed(0)}%
                </span>
              </div>

              <div className="flex items-baseline gap-2">
                <span className="text-2xl font-bold font-mono text-foreground">
                  {(biasData.heuristic_conviction * 100).toFixed(0)}%
                </span>
                <span className="text-xs text-muted-foreground">confidence</span>
              </div>

              <div className="space-y-1">
                <div className="h-1.5 w-full bg-muted/40 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, biasData.heuristic_conviction * 100)}%` }}
                  />
                </div>
                <div className="flex justify-between text-[10px] text-muted-foreground">
                  <span>Coverage: {(biasData.coverage_pct).toFixed(0)}% (7 of 7)</span>
                  <span className="text-emerald-400">OPTIMAL</span>
                </div>
              </div>
            </div>

            {/* Trend & Timeframe Alignment */}
            <div className="space-y-2 border-b md:border-b-0 md:border-r border-border/40 pb-4 md:pb-0 pr-0 md:pr-4">
              <div className="text-xs text-muted-foreground font-medium uppercase tracking-wider">
                Timeframe Alignment
              </div>
              <div className="flex items-center gap-2">
                <Badge
                  variant="outline"
                  className={`text-xs font-semibold px-2.5 py-1 ${
                    biasData.htf_ltf_alignment.includes('BULLISH')
                      ? 'border-emerald-500/40 text-emerald-400 bg-emerald-500/10'
                      : biasData.htf_ltf_alignment.includes('BEARISH')
                      ? 'border-rose-500/40 text-rose-400 bg-rose-500/10'
                      : 'border-border text-foreground bg-muted/20'
                  }`}
                >
                  {biasData.htf_ltf_alignment.replace('_', ' ')}
                </Badge>
              </div>
              <div className="text-[11px] text-muted-foreground leading-tight flex items-center gap-1.5">
                <Clock className="w-3 h-3 text-muted-foreground" />
                <span>Session: {biasData.market_session || 'REGULAR'}</span>
              </div>
            </div>

            {/* Reference Index Spot & Timestamp */}
            <div className="space-y-2">
              <div className="text-xs text-muted-foreground font-medium uppercase tracking-wider">
                Reference Spot Price
              </div>
              <div className="text-2xl font-bold font-mono text-foreground">
                ₹{formatNum(biasData.reference_price, 2)}
              </div>
              <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {biasData.evaluation_timestamp ? new Date(biasData.evaluation_timestamp).toLocaleTimeString() : '—'}
                </span>
                <span className="text-emerald-400 font-mono text-[10px]">CONFIG v{biasData.config_version}</span>
              </div>
            </div>
          </div>

          {/* Stale warnings banner if any */}
          {biasData.stale_warnings && biasData.stale_warnings.length > 0 && (
            <div className="mt-4 pt-3 border-t border-border/40 flex items-center gap-2 text-xs text-amber-400 bg-amber-500/5 px-3 py-1.5 rounded">
              <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
              <span>{biasData.stale_warnings.join(' • ')}</span>
            </div>
          )}
        </Card>
      )}

      {/* 3. Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-border/50 pb-2">
        <button
          onClick={() => setActiveTab('factors')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'factors'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Sliders className="w-3.5 h-3.5" />
          7-Factor Breakdown & Weights ({biasData?.factors?.length || 7})
        </button>

        <button
          onClick={() => setActiveTab('timeframes')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'timeframes'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <BarChart2 className="w-3.5 h-3.5" />
          Multi-Timeframe Trend Synthesis (5m → 1d)
        </button>

        <button
          onClick={() => setActiveTab('scenarios')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'scenarios'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Target className="w-3.5 h-3.5" />
          Conditional Market Scenarios ({Object.keys(biasData?.scenarios || {}).length || 3})
        </button>

        <button
          onClick={() => setActiveTab('evidence')}
          className={`flex items-center gap-2 px-3 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'evidence'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Scale className="w-3.5 h-3.5" />
          Evidence & Correlation Audit
        </button>
      </div>

      {/* TAB 1: 7-FACTOR BREAKDOWN & CONTRIBUTIONS */}
      {activeTab === 'factors' && biasData && (
        <div className="space-y-4">
          {/* Correlation summary pill banner */}
          {biasData.correlation_summary && (
            <div className="p-3 bg-muted/20 border border-border/50 rounded-lg text-xs text-muted-foreground flex items-center gap-2">
              <Scale className="w-4 h-4 text-primary shrink-0" />
              <span>{biasData.correlation_summary}</span>
            </div>
          )}

          {/* Factor Cards Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {biasData.factors.map((factor: FactorResultItem) => (
              <Card
                key={factor.factor_name}
                className="p-4 bg-card/60 border-border/70 hover:border-primary/40 transition-all flex flex-col justify-between"
              >
                <div>
                  {/* Factor Header */}
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-foreground text-sm">{factor.display_name}</span>
                        <Badge variant="outline" className="text-[10px] uppercase font-mono py-0 px-1.5">
                          {factor.correlation_cluster.replace('_', ' ')}
                        </Badge>
                      </div>
                      <span className="text-[11px] text-muted-foreground font-mono">{factor.factor_name}</span>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <Badge
                        variant="neutral"
                        className={`text-xs font-bold font-mono px-2 py-0.5 border ${getScoreColor(factor.score)}`}
                      >
                        {factor.score > 0 ? `+${formatNum(factor.score, 1)}` : formatNum(factor.score, 1)}
                      </Badge>
                    </div>
                  </div>

                  {/* Factor Metrics & Weights Grid */}
                  <div className="grid grid-cols-3 gap-2 bg-muted/20 rounded p-2.5 mb-3 text-center">
                    <div>
                      <span className="text-[10px] text-muted-foreground block">Raw / Norm Weight</span>
                      <span className="text-xs font-mono font-bold text-foreground">
                        {(factor.raw_weight * 100).toFixed(0)}% / {(factor.normalized_weight * 100).toFixed(0)}%
                      </span>
                    </div>

                    <div>
                      <span className="text-[10px] text-muted-foreground block">Contribution</span>
                      <span
                        className={`text-xs font-mono font-bold ${
                          factor.weighted_contribution > 0
                            ? 'text-emerald-400'
                            : factor.weighted_contribution < 0
                            ? 'text-rose-400'
                            : 'text-muted-foreground'
                        }`}
                      >
                        {factor.weighted_contribution > 0
                          ? `+${formatNum(factor.weighted_contribution, 1)}`
                          : formatNum(factor.weighted_contribution, 1)}{' '}
                        pts
                      </span>
                    </div>

                    <div>
                      <span className="text-[10px] text-muted-foreground block">Confidence</span>
                      <span className="text-xs font-mono font-bold text-primary">
                        {(factor.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                  </div>

                  {/* Supporting Observations */}
                  {factor.supporting_observations && factor.supporting_observations.length > 0 && (
                    <div className="space-y-1.5 mb-2.5">
                      <span className="text-[11px] font-semibold text-emerald-400 flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3" />
                        Supporting Factors ({factor.supporting_observations.length})
                      </span>
                      <ul className="space-y-1 text-xs text-muted-foreground pl-4">
                        {factor.supporting_observations.map((obs, idx) => (
                          <li key={idx} className="list-disc text-[11px] leading-relaxed">
                            {obs}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Conflicting Observations */}
                  {factor.conflicting_observations && factor.conflicting_observations.length > 0 && (
                    <div className="space-y-1.5 mb-2.5">
                      <span className="text-[11px] font-semibold text-rose-400 flex items-center gap-1">
                        <AlertTriangle className="w-3 h-3" />
                        Conflicting Headwinds ({factor.conflicting_observations.length})
                      </span>
                      <ul className="space-y-1 text-xs text-muted-foreground pl-4">
                        {factor.conflicting_observations.map((obs, idx) => (
                          <li key={idx} className="list-disc text-[11px] leading-relaxed text-rose-300/80">
                            {obs}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Overlap notes */}
                  {factor.overlap_notes && (
                    <p className="text-[10px] text-muted-foreground/80 italic mt-2 border-t border-border/30 pt-1.5">
                      {factor.overlap_notes}
                    </p>
                  )}
                </div>

                {/* Factor Footer Badge strip */}
                <div className="flex items-center justify-between text-[10px] text-muted-foreground pt-3 border-t border-border/30 mt-2">
                  <div className="flex items-center gap-1.5">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                    <span>{factor.freshness}</span>
                  </div>
                  <Badge variant="neutral" className="text-[9px] py-0 px-1 font-mono">
                    {factor.provenance || 'SIMULATED'}
                  </Badge>
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* TAB 2: MULTI-TIMEFRAME TREND SYNTHESIS */}
      {activeTab === 'timeframes' && biasData && (
        <div className="space-y-4">
          <Card className="p-4 bg-card/60 border-border/70">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-sm font-bold text-foreground">Multi-Timeframe Trend Alignment</h3>
                <p className="text-xs text-muted-foreground">
                  Cross-timeframe consensus assessment from intraday execution (5m) to macro trend (1d)
                </p>
              </div>
              <Badge variant="outline" className="border-primary/40 text-primary text-xs">
                HTF/LTF: {biasData.htf_ltf_alignment}
              </Badge>
            </div>

            {/* Timeframe Cards Grid */}
            <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
              {biasData.multi_timeframe_analysis.map((tf: TimeframeBiasItem) => (
                <div
                  key={tf.timeframe}
                  className="p-3.5 rounded-lg border bg-muted/10 border-border/60 hover:border-primary/40 transition-all space-y-2.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-bold font-mono text-foreground">{tf.timeframe}</span>
                    <Badge variant={getBiasBadgeVariant(tf.bias)} className="text-[10px] font-bold py-0 px-1.5">
                      {tf.bias}
                    </Badge>
                  </div>

                  <div className="flex items-baseline justify-between">
                    <span
                      className={`text-xl font-extrabold font-mono ${
                        tf.score > 0 ? 'text-emerald-400' : tf.score < 0 ? 'text-rose-400' : 'text-muted-foreground'
                      }`}
                    >
                      {tf.score > 0 ? `+${formatNum(tf.score, 1)}` : formatNum(tf.score, 1)}
                    </span>
                    <span className="text-[10px] text-muted-foreground font-mono">
                      {(tf.conviction * 100).toFixed(0)}% conv
                    </span>
                  </div>

                  <div className="text-[11px] text-muted-foreground leading-snug min-h-[3rem]">
                    {tf.summary}
                  </div>

                  <div className="pt-2 border-t border-border/30 flex items-center justify-between text-[10px]">
                    <span className="text-muted-foreground">Trend Alignment:</span>
                    <span
                      className={`font-semibold ${
                        tf.trend_alignment === 'CONFIRMING'
                          ? 'text-emerald-400'
                          : tf.trend_alignment === 'CONFLICTING'
                          ? 'text-rose-400'
                          : 'text-amber-400'
                      }`}
                    >
                      {tf.trend_alignment}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          {/* Trend Exhaustion Warning */}
          {biasData.trend_exhaustion_warning && (
            <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-lg text-xs text-amber-300 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
              <span>{biasData.trend_exhaustion_warning}</span>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: CONDITIONAL MARKET SCENARIOS */}
      {activeTab === 'scenarios' && biasData && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Object.entries(biasData.scenarios).map(([key, scenario]: [string, MarketScenarioItem]) => {
              const isBull = scenario.scenario_type === 'BULLISH'
              const isBear = scenario.scenario_type === 'BEARISH'

              return (
                <Card
                  key={key}
                  className={`p-4 bg-card/60 border transition-all flex flex-col justify-between ${
                    isBull
                      ? 'border-emerald-500/40 hover:border-emerald-500/60'
                      : isBear
                      ? 'border-rose-500/40 hover:border-rose-500/60'
                      : 'border-amber-500/40 hover:border-amber-500/60'
                  }`}
                >
                  <div className="space-y-3">
                    {/* Header */}
                    <div className="flex items-center justify-between">
                      <Badge
                        variant={getBiasBadgeVariant(scenario.scenario_type)}
                        className="text-xs font-bold px-2 py-0.5"
                      >
                        {scenario.scenario_type} SCENARIO
                      </Badge>
                      {isBull && scenario.breakout_level && (
                        <span className="text-xs font-mono font-bold text-emerald-400">
                          Breakout: ₹{formatNum(scenario.breakout_level, 1)}
                        </span>
                      )}
                      {isBear && scenario.breakdown_level && (
                        <span className="text-xs font-mono font-bold text-rose-400">
                          Breakdown: ₹{formatNum(scenario.breakdown_level, 1)}
                        </span>
                      )}
                    </div>

                    <h4 className="text-sm font-bold text-foreground">{scenario.title}</h4>

                    {/* Trigger Conditions */}
                    <div className="space-y-1.5">
                      <span className="text-[11px] font-semibold text-foreground flex items-center gap-1.5">
                        <Zap className="w-3.5 h-3.5 text-amber-400" />
                        Trigger Conditions
                      </span>
                      <ul className="space-y-1 text-xs text-muted-foreground pl-4">
                        {scenario.trigger_conditions.map((trig, idx) => (
                          <li key={idx} className="list-disc text-[11px] leading-relaxed">
                            {trig}
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* Confirmation Requirements */}
                    <div className="space-y-1.5">
                      <span className="text-[11px] font-semibold text-foreground flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                        Confirmation Requirements
                      </span>
                      <ul className="space-y-1 text-xs text-muted-foreground pl-4">
                        {scenario.confirmation_requirements.map((req, idx) => (
                          <li key={idx} className="list-disc text-[11px] leading-relaxed">
                            {req}
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* Invalidating Conditions */}
                    <div className="space-y-1.5">
                      <span className="text-[11px] font-semibold text-rose-400 flex items-center gap-1.5">
                        <XCircle className="w-3.5 h-3.5 text-rose-400" />
                        Invalidating Conditions
                      </span>
                      <ul className="space-y-1 text-xs text-muted-foreground pl-4">
                        {scenario.invalidating_conditions.map((inv, idx) => (
                          <li key={idx} className="list-disc text-[11px] leading-relaxed text-rose-300/80">
                            {inv}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {/* Range bounds if neutral */}
                  {scenario.range_bounds && (
                    <div className="pt-3 border-t border-border/30 mt-3 text-xs flex justify-between font-mono text-muted-foreground">
                      <span>Range Low: ₹{formatNum(scenario.range_bounds.lower, 1)}</span>
                      <span>Range High: ₹{formatNum(scenario.range_bounds.upper, 1)}</span>
                    </div>
                  )}
                </Card>
              )
            })}
          </div>
        </div>
      )}

      {/* TAB 4: EVIDENCE & CORRELATION AUDIT */}
      {activeTab === 'evidence' && biasData && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {/* Bullish Evidence */}
            <Card className="p-4 bg-card/60 border-border/70 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                  <TrendingUp className="w-4 h-4" />
                  Bullish Evidence ({biasData.bullish_evidence.length})
                </span>
              </div>
              <ul className="space-y-2 text-xs text-muted-foreground pl-4">
                {biasData.bullish_evidence.map((ev, idx) => (
                  <li key={idx} className="list-disc text-[11px] leading-relaxed text-emerald-300/90">
                    {ev}
                  </li>
                ))}
              </ul>
            </Card>

            {/* Bearish Evidence */}
            <Card className="p-4 bg-card/60 border-border/70 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-rose-400 uppercase tracking-wider flex items-center gap-1.5">
                  <TrendingDown className="w-4 h-4" />
                  Bearish Evidence ({biasData.bearish_evidence.length})
                </span>
              </div>
              <ul className="space-y-2 text-xs text-muted-foreground pl-4">
                {biasData.bearish_evidence.map((ev, idx) => (
                  <li key={idx} className="list-disc text-[11px] leading-relaxed text-rose-300/90">
                    {ev}
                  </li>
                ))}
              </ul>
            </Card>

            {/* Conflicting Evidence */}
            <Card className="p-4 bg-card/60 border-border/70 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-amber-400 uppercase tracking-wider flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4" />
                  Conflicting Divergences ({biasData.conflicting_evidence.length})
                </span>
              </div>
              <ul className="space-y-2 text-xs text-muted-foreground pl-4">
                {biasData.conflicting_evidence.map((ev, idx) => (
                  <li key={idx} className="list-disc text-[11px] leading-relaxed text-amber-300/90">
                    {ev}
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>
      )}

      {/* 4. Telemetry Footer */}
      {systemStatus && (
        <div className="text-[11px] text-muted-foreground/80 flex flex-wrap items-center justify-between gap-2 border-t border-border/40 pt-3">
          <div className="flex items-center gap-3">
            <span>Status: <strong className="text-emerald-400">{systemStatus.module_12_status}</strong></span>
            <span>Config: <strong>v{systemStatus.active_config_version}</strong></span>
            <span>Historical Evaluations: <strong>{systemStatus.total_evaluations}</strong></span>
          </div>
          <div className="flex items-center gap-2">
            <span>Supported: {systemStatus.supported_instruments.join(', ')}</span>
            <Badge variant="outline" className="text-[9px] py-0 px-1 border-muted-foreground/30">
              Deterministic Heuristics
            </Badge>
          </div>
        </div>
      )}
    </div>
  )
}
