import React, { useState, useEffect, useCallback } from 'react'
import {
  Sunrise,
  Sunset,
  RefreshCw,
  ShieldAlert,
  AlertTriangle,
  Layers,
  Activity,
  CheckCircle2,
  Zap,
  Play,
  FileText,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import type {
  DailyMarketReportResponse,
  IntradayMonitorStatusResponse,
  SchedulerJobItem,
  SchedulerJobExecutionLogResponse,
  InstrumentAnalysisItem,
} from '@/types/dailyIntelligence'

type DailyTab = 'morning' | 'intraday' | 'eod' | 'scheduler'

export const DailyIntelligence: React.FC = () => {
  const [activeTab, setActiveTab] = useState<DailyTab>('morning')

  // Data states
  const [morningBrief, setMorningBrief] = useState<DailyMarketReportResponse | null>(null)
  const [eodSummary, setEodSummary] = useState<DailyMarketReportResponse | null>(null)
  const [intradayStatus, setIntradayStatus] = useState<IntradayMonitorStatusResponse | null>(null)
  const [jobsList, setJobsList] = useState<SchedulerJobItem[]>([])
  const [jobLogs, setJobLogs] = useState<SchedulerJobExecutionLogResponse[]>([])

  // Operational states
  const [loading, setLoading] = useState<boolean>(true)
  const [generatingMorning, setGeneratingMorning] = useState<boolean>(false)
  const [generatingEod, setGeneratingEod] = useState<boolean>(false)
  const [runningIntraday, setRunningIntraday] = useState<boolean>(false)
  const [triggeringJob, setTriggeringJob] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)

  // 1. Fetch Morning Brief
  const fetchMorningBrief = useCallback(async () => {
    try {
      const resp = await apiClient.get<DailyMarketReportResponse>('/operations/morning-brief/latest')
      setMorningBrief(resp.data)
    } catch (err) {
      console.warn('Failed to load latest morning brief:', err)
    }
  }, [])

  // 2. Fetch EOD Summary
  const fetchEodSummary = useCallback(async () => {
    try {
      const resp = await apiClient.get<DailyMarketReportResponse>('/operations/eod-summary/latest')
      setEodSummary(resp.data)
    } catch (err) {
      console.warn('Failed to load latest EOD summary:', err)
    }
  }, [])

  // 3. Fetch Intraday Monitor
  const fetchIntradayMonitor = useCallback(async () => {
    try {
      const resp = await apiClient.get<IntradayMonitorStatusResponse>('/operations/intraday-monitor/status')
      setIntradayStatus(resp.data)
    } catch (err) {
      console.warn('Failed to load intraday monitor status:', err)
    }
  }, [])

  // 4. Fetch Operational Jobs & Logs
  const fetchJobsAndLogs = useCallback(async () => {
    try {
      const [jobsResp, logsResp] = await Promise.all([
        apiClient.get<SchedulerJobItem[]>('/operations/jobs'),
        apiClient.get<SchedulerJobExecutionLogResponse[]>('/operations/jobs/history', { params: { limit: 20 } }),
      ])
      setJobsList(jobsResp.data)
      setJobLogs(logsResp.data)
    } catch (err) {
      console.warn('Failed to load scheduler jobs:', err)
    }
  }, [])

  // Refresh All Data
  const refreshAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    await Promise.all([
      fetchMorningBrief(),
      fetchEodSummary(),
      fetchIntradayMonitor(),
      fetchJobsAndLogs(),
    ])
    setLoading(false)
  }, [fetchMorningBrief, fetchEodSummary, fetchIntradayMonitor, fetchJobsAndLogs])

  useEffect(() => {
    refreshAll()
  }, [refreshAll])

  // Clear success notification
  useEffect(() => {
    if (actionSuccess) {
      const t = setTimeout(() => setActionSuccess(null), 4000)
      return () => clearTimeout(t)
    }
  }, [actionSuccess])

  // Trigger Morning Brief Generation
  const handleGenerateMorningBrief = async () => {
    try {
      setGeneratingMorning(true)
      setError(null)
      const resp = await apiClient.post<DailyMarketReportResponse>('/operations/morning-brief/generate', {
        force_refresh: true,
        symbols: ['NIFTY 50', 'BANK NIFTY', 'FINNIFTY'],
      })
      setMorningBrief(resp.data)
      setActionSuccess('Morning Market Brief generated successfully.')
    } catch (err) {
      console.error('Failed to generate morning brief:', err)
      setError('Morning Brief generation failed.')
    } finally {
      setGeneratingMorning(false)
    }
  }

  // Trigger EOD Summary Generation
  const handleGenerateEodSummary = async () => {
    try {
      setGeneratingEod(true)
      setError(null)
      const resp = await apiClient.post<DailyMarketReportResponse>('/operations/eod-summary/generate', {
        force_refresh: true,
        symbols: ['NIFTY 50', 'BANK NIFTY', 'FINNIFTY'],
      })
      setEodSummary(resp.data)
      setActionSuccess('Evening EOD Summary generated successfully.')
    } catch (err) {
      console.error('Failed to generate EOD summary:', err)
      setError('EOD Summary generation failed.')
    } finally {
      setGeneratingEod(false)
    }
  }

  // Force Intraday Monitor Cycle
  const handleTriggerIntradayCycle = async () => {
    try {
      setRunningIntraday(true)
      setError(null)
      const resp = await apiClient.post<IntradayMonitorStatusResponse>('/operations/intraday-monitor/cycle')
      setIntradayStatus(resp.data)
      setActionSuccess('Intraday monitoring cycle executed successfully.')
    } catch (err) {
      console.error('Failed to run intraday cycle:', err)
      setError('Intraday cycle trigger failed.')
    } finally {
      setRunningIntraday(false)
    }
  }

  // Trigger Specific Operational Job
  const handleTriggerJob = async (jobId: string) => {
    try {
      setTriggeringJob(jobId)
      setError(null)
      await apiClient.post(`/operations/jobs/${jobId}/trigger`, null, { params: { force: true } })
      setActionSuccess(`Job '${jobId}' triggered successfully.`)
      await fetchJobsAndLogs()
    } catch (err) {
      console.error(`Failed to trigger job ${jobId}:`, err)
      setError(`Failed to trigger job ${jobId}.`)
    } finally {
      setTriggeringJob(null)
    }
  }

  // Format Helper
  const formatNum = (val: number | null | undefined, decimals: number = 2) => {
    if (val === null || val === undefined || isNaN(val)) return '—'
    return val.toLocaleString('en-IN', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* 1. Header & Telemetry */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border/40 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2 bg-amber-500/10 rounded-lg text-amber-400 border border-amber-500/20">
              <Sunrise className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  Daily Intelligence & Automation Operations
                </h1>
                <Badge variant="outline" className="border-amber-500/40 text-amber-400 text-xs">
                  Modules 17 & 18
                </Badge>
                <Badge variant="warning" className="text-xs">
                  {morningBrief?.provenance || 'MIXED_PROVENANCE'}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                Automated Morning Preparation (08:45 IST), Intraday Telemetry, EOD Market Summary (15:45 IST), and 10 recurring scheduler jobs
              </p>
            </div>
          </div>
        </div>

        {/* Global Controls & Refresh */}
        <div className="flex items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={refreshAll}
            disabled={loading}
            className="text-xs h-8 gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh All
          </Button>
        </div>
      </div>

      {/* Mandatory Non-Broker Execution Disclaimer */}
      <div className="bg-amber-950/20 border border-amber-500/30 rounded-lg p-3 text-xs text-amber-200/90 flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div className="leading-relaxed">
          <span className="font-semibold text-amber-300">NOTICE: </span>
          Daily intelligence briefs, automated preparation notes, and end-of-day reports synthesize deterministic heuristic models, news sentiment, and simulated market feeds. They do not constitute financial advice or live trade recommendations.
        </div>
      </div>

      {/* Action Success Toast Banner */}
      {actionSuccess && (
        <div className="bg-emerald-950/30 border border-emerald-500/40 rounded-lg p-3 text-xs text-emerald-300 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <span>{actionSuccess}</span>
          </div>
          <button onClick={() => setActionSuccess(null)} className="text-emerald-400 hover:text-emerald-200 text-xs">
            ✕
          </button>
        </div>
      )}

      {/* Action Error Banner */}
      {error && (
        <div className="bg-rose-950/30 border border-rose-500/40 rounded-lg p-3 text-xs text-rose-300 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-rose-400" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-rose-400 hover:text-rose-200 text-xs">
            ✕
          </button>
        </div>
      )}

      {/* 2. Primary Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-border/50 pb-2">
        <button
          onClick={() => setActiveTab('morning')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'morning'
              ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Sunrise className="w-3.5 h-3.5" />
          Morning Market Preparation
        </button>

        <button
          onClick={() => setActiveTab('intraday')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'intraday'
              ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Activity className="w-3.5 h-3.5" />
          Intraday Monitor & Health
        </button>

        <button
          onClick={() => setActiveTab('eod')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'eod'
              ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Sunset className="w-3.5 h-3.5" />
          Evening EOD Summary
        </button>

        <button
          onClick={() => setActiveTab('scheduler')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'scheduler'
              ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Layers className="w-3.5 h-3.5" />
          Scheduler Jobs & Logs ({jobsList.length})
        </button>
      </div>

      {/* =========================================================================
          TAB 1: MORNING MARKET PREPARATION
          ========================================================================= */}
      {activeTab === 'morning' && (
        <div className="space-y-6">
          {/* Hero Headline & Action Card */}
          <Card className="p-5 bg-card/60 backdrop-blur border-border/70 space-y-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-border/40 pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="text-[10px] font-mono text-amber-400 border-amber-500/40">
                    MORNING PREP
                  </Badge>
                  <span className="text-xs text-muted-foreground font-mono">
                    Session: {morningBrief?.session_date || '2026-11-13'}
                  </span>
                  <span className="text-xs text-muted-foreground font-mono">
                    Generated: {morningBrief?.generated_at ? new Date(morningBrief.generated_at).toLocaleTimeString() : '—'}
                  </span>
                </div>
                <h2 className="text-base font-bold text-foreground mt-1">
                  {morningBrief?.headline || 'Morning Market Preparation Brief'}
                </h2>
              </div>

              <Button
                size="sm"
                onClick={handleGenerateMorningBrief}
                disabled={generatingMorning}
                className="text-xs h-8 gap-1.5 bg-amber-600 hover:bg-amber-500 text-white font-semibold"
              >
                <Zap className={`w-3.5 h-3.5 ${generatingMorning ? 'animate-bounce' : ''}`} />
                {generatingMorning ? 'Generating Brief...' : 'Generate Fresh Brief'}
              </Button>
            </div>

            {/* Global Cues & GIFT Nifty Gap Analysis */}
            {morningBrief?.structured_payload?.global_cues && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs font-mono">
                {/* GIFT Nifty Gap Box */}
                <div className="p-3.5 rounded-lg bg-muted/15 border border-border/40 space-y-1.5">
                  <span className="text-muted-foreground block text-[10px] uppercase font-bold">GIFT Nifty Projection</span>
                  <div className="flex items-baseline gap-2">
                    <span className="text-xl font-bold text-foreground">
                      ₹{formatNum(morningBrief.structured_payload.global_cues.gift_nifty?.price, 1)}
                    </span>
                    <Badge variant="success" className="text-[10px] py-0 px-1 font-bold">
                      {morningBrief.structured_payload.global_cues.gift_nifty?.gap_type || 'GAP UP'} (
                      {(morningBrief.structured_payload.global_cues.gift_nifty?.gap_points ?? 0) > 0 ? `+` : ''}
                      {formatNum(morningBrief.structured_payload.global_cues.gift_nifty?.gap_points, 0)} pts)
                    </Badge>
                  </div>
                  <span className="text-[11px] text-muted-foreground block">
                    Status: {morningBrief.structured_payload.global_cues.gift_nifty?.status || 'LICENSE_REQUIRED'}
                  </span>
                </div>

                {/* Macro Risk Environment */}
                <div className="p-3.5 rounded-lg bg-muted/15 border border-border/40 space-y-1.5">
                  <span className="text-muted-foreground block text-[10px] uppercase font-bold">Global Risk Environment</span>
                  <div className="flex items-center gap-2">
                    <Badge variant="outline" className="text-xs font-bold text-primary border-primary/40">
                      {morningBrief.structured_payload.global_cues.risk_environment || 'MIXED'}
                    </Badge>
                    <span className="text-foreground font-bold text-sm">
                      Score: {formatNum(morningBrief.structured_payload.global_cues.composite_score, 1)}
                    </span>
                  </div>
                  <span className="text-[11px] text-muted-foreground block">
                    Sentiment: {morningBrief.structured_payload.global_cues.overall_sentiment || 'NEUTRAL'}
                  </span>
                </div>

                {/* Institutional Cash Flow Summary */}
                <div className="p-3.5 rounded-lg bg-muted/15 border border-border/40 space-y-1.5">
                  <span className="text-muted-foreground block text-[10px] uppercase font-bold">EOD Institutional Flows</span>
                  <div className="flex items-baseline justify-between text-xs">
                    <span>FII Net:</span>
                    <span className="font-bold text-emerald-400">
                      +₹{formatNum(morningBrief.structured_payload.global_cues.institutional_flows?.fii_net, 1)} Cr
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between text-xs">
                    <span>DII Net:</span>
                    <span className="font-bold text-rose-400">
                      ₹{formatNum(morningBrief.structured_payload.global_cues.institutional_flows?.dii_net, 1)} Cr
                    </span>
                  </div>
                </div>
              </div>
            )}
          </Card>

          {/* Key Indices Bias & Support/Resistance Levels Grid */}
          {morningBrief?.structured_payload?.instrument_analysis && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-foreground">
                Key Index Opening Setup & Support / Resistance Matrix
              </h3>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {Object.entries(morningBrief.structured_payload.instrument_analysis).map(([sym, item]) => {
                  const inst = item as InstrumentAnalysisItem
                  return (
                    <Card key={sym} className="p-4 bg-card/60 border-border/70 space-y-3">
                      <div className="flex items-center justify-between border-b border-border/30 pb-2">
                        <span className="font-bold text-sm text-foreground">{sym}</span>
                        <Badge
                          variant={inst.bias_classification?.includes('BULL') ? 'success' : inst.bias_classification?.includes('BEAR') ? 'destructive' : 'neutral'}
                          className="text-xs font-bold"
                        >
                          {inst.bias_classification || 'NEUTRAL'} ({formatNum(inst.combined_score, 1)})
                        </Badge>
                      </div>

                      <div className="text-xs font-mono space-y-1">
                        <div className="flex justify-between text-muted-foreground">
                          <span>Reference Price:</span>
                          <span className="font-bold text-foreground">₹{formatNum(inst.current_price, 2)}</span>
                        </div>
                        <div className="flex justify-between text-muted-foreground">
                          <span>Conviction:</span>
                          <span className="font-bold text-primary">{((inst.conviction || 0) * 100).toFixed(0)}%</span>
                        </div>
                      </div>

                      {/* Pivot Levels Ladder */}
                      {inst.pivots && (
                        <div className="p-2.5 rounded bg-muted/15 border border-border/30 font-mono text-[11px] space-y-1">
                          <div className="flex justify-between text-rose-400">
                            <span>Resistance 2 (R2):</span>
                            <span className="font-bold">₹{formatNum(inst.pivots.r2, 1)}</span>
                          </div>
                          <div className="flex justify-between text-rose-300">
                            <span>Resistance 1 (R1):</span>
                            <span className="font-bold">₹{formatNum(inst.pivots.r1, 1)}</span>
                          </div>
                          <div className="flex justify-between text-amber-400 font-bold border-y border-border/40 py-0.5">
                            <span>Daily Pivot (PP):</span>
                            <span>₹{formatNum(inst.pivots.pivot, 1)}</span>
                          </div>
                          <div className="flex justify-between text-emerald-300">
                            <span>Support 1 (S1):</span>
                            <span className="font-bold">₹{formatNum(inst.pivots.s1, 1)}</span>
                          </div>
                          <div className="flex justify-between text-emerald-400">
                            <span>Support 2 (S2):</span>
                            <span className="font-bold">₹{formatNum(inst.pivots.s2, 1)}</span>
                          </div>
                        </div>
                      )}
                    </Card>
                  )
                })}
              </div>
            </div>
          )}

          {/* Formatted Markdown Report Viewer */}
          {morningBrief?.content_markdown && (
            <Card className="p-5 bg-card/60 border-border/70 space-y-3">
              <div className="flex items-center justify-between border-b border-border/30 pb-2">
                <span className="text-xs font-bold text-foreground uppercase tracking-wider flex items-center gap-1.5">
                  <FileText className="w-4 h-4 text-primary" />
                  Structured Morning Preparation Report
                </span>
                <span className="text-[10px] text-muted-foreground font-mono">
                  Report ID: {morningBrief.report_id}
                </span>
              </div>

              <div className="prose prose-invert max-w-none text-xs leading-relaxed text-muted-foreground space-y-3 bg-muted/10 p-4 rounded-lg font-mono">
                <pre className="whitespace-pre-wrap font-sans text-xs text-foreground/90">
                  {morningBrief.content_markdown}
                </pre>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* =========================================================================
          TAB 2: INTRADAY MONITOR & LIVE HEALTH
          ========================================================================= */}
      {activeTab === 'intraday' && intradayStatus && (
        <div className="space-y-6">
          <Card className="p-5 bg-card/60 backdrop-blur border-border/70 space-y-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-border/40 pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className={`w-2.5 h-2.5 rounded-full ${intradayStatus.feed_connected ? 'bg-emerald-400' : 'bg-rose-400'}`} />
                  <h3 className="text-sm font-bold text-foreground">
                    Intraday Continuous Market Telemetry
                  </h3>
                  <Badge variant={intradayStatus.feed_connected ? 'success' : 'destructive'} className="text-[10px]">
                    {intradayStatus.feed_connected ? 'FEED CONNECTED' : 'FEED DISCONNECTED'}
                  </Badge>
                  <Badge variant="outline" className="text-[10px] font-mono">
                    {intradayStatus.data_freshness_status}
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {intradayStatus.session_message} (Last cycle: {intradayStatus.last_cycle_duration_ms}ms)
                </p>
              </div>

              <Button
                size="sm"
                onClick={handleTriggerIntradayCycle}
                disabled={runningIntraday}
                className="text-xs h-8 gap-1.5 bg-blue-600 hover:bg-blue-500 text-white font-semibold"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${runningIntraday ? 'animate-spin' : ''}`} />
                {runningIntraday ? 'Evaluating...' : 'Trigger Intraday Cycle'}
              </Button>
            </div>

            {/* Operational Counters */}
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3 text-center">
              <div className="p-3 rounded bg-muted/15 border border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase block font-bold">Alerts Evaluated</span>
                <span className="text-lg font-bold font-mono text-foreground">{intradayStatus.alerts_evaluated_count}</span>
              </div>

              <div className="p-3 rounded bg-muted/15 border border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase block font-bold">Alerts Dispatched</span>
                <span className="text-lg font-bold font-mono text-amber-400">{intradayStatus.alerts_dispatched_count}</span>
              </div>

              <div className="p-3 rounded bg-muted/15 border border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase block font-bold">Alerts Expired</span>
                <span className="text-lg font-bold font-mono text-muted-foreground">{intradayStatus.alerts_expired_count}</span>
              </div>

              <div className="p-3 rounded bg-muted/15 border border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase block font-bold">Proposals Assessed</span>
                <span className="text-lg font-bold font-mono text-foreground">{intradayStatus.proposals_assessed_count}</span>
              </div>

              <div className="p-3 rounded bg-muted/15 border border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase block font-bold">Proposals Approved</span>
                <span className="text-lg font-bold font-mono text-emerald-400">{intradayStatus.proposals_approved_count}</span>
              </div>

              <div className="p-3 rounded bg-muted/15 border border-border/40">
                <span className="text-[10px] text-muted-foreground uppercase block font-bold">Journal Entries</span>
                <span className="text-lg font-bold font-mono text-primary">{intradayStatus.journal_entries_logged}</span>
              </div>
            </div>

            {/* Health Warnings */}
            {intradayStatus.health_warnings && intradayStatus.health_warnings.length > 0 && (
              <div className="p-3 rounded bg-amber-950/20 border border-amber-500/40 text-xs text-amber-300 space-y-1">
                <span className="font-bold flex items-center gap-1.5 text-amber-400">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  Active Health Warnings ({intradayStatus.health_warnings.length}):
                </span>
                <ul className="list-disc pl-5 space-y-0.5">
                  {intradayStatus.health_warnings.map((w, idx) => (
                    <li key={idx}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* =========================================================================
          TAB 3: EVENING EOD SUMMARY
          ========================================================================= */}
      {activeTab === 'eod' && (
        <div className="space-y-6">
          <Card className="p-5 bg-card/60 backdrop-blur border-border/70 space-y-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-border/40 pb-3">
              <div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="text-[10px] font-mono text-purple-400 border-purple-500/40">
                    EOD SUMMARY
                  </Badge>
                  <span className="text-xs text-muted-foreground font-mono">
                    Session: {eodSummary?.session_date || '2026-11-13'}
                  </span>
                  <span className="text-xs text-muted-foreground font-mono">
                    Generated: {eodSummary?.generated_at ? new Date(eodSummary.generated_at).toLocaleTimeString() : '—'}
                  </span>
                </div>
                <h2 className="text-base font-bold text-foreground mt-1">
                  {eodSummary?.headline || 'Evening EOD Market Summary Report'}
                </h2>
              </div>

              <Button
                size="sm"
                onClick={handleGenerateEodSummary}
                disabled={generatingEod}
                className="text-xs h-8 gap-1.5 bg-purple-600 hover:bg-purple-500 text-white font-semibold"
              >
                <Zap className={`w-3.5 h-3.5 ${generatingEod ? 'animate-bounce' : ''}`} />
                {generatingEod ? 'Generating EOD...' : 'Generate Fresh EOD Report'}
              </Button>
            </div>

            {/* EOD Markdown Content */}
            {eodSummary?.content_markdown && (
              <div className="prose prose-invert max-w-none text-xs leading-relaxed text-muted-foreground space-y-3 bg-muted/10 p-4 rounded-lg font-mono">
                <pre className="whitespace-pre-wrap font-sans text-xs text-foreground/90">
                  {eodSummary.content_markdown}
                </pre>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* =========================================================================
          TAB 4: SCHEDULER JOBS & LOGS
          ========================================================================= */}
      {activeTab === 'scheduler' && (
        <div className="space-y-6">
          {/* Active Jobs Catalog */}
          <Card className="p-4 bg-card/60 border-border/70 space-y-3">
            <div className="flex items-center justify-between border-b border-border/40 pb-2">
              <div>
                <h3 className="text-sm font-bold text-foreground">Operational Automation Background Jobs</h3>
                <p className="text-xs text-muted-foreground">
                  APScheduler registered workflows maintaining market data, intelligence synchronization, and automated reports
                </p>
              </div>
              <Badge variant="neutral" className="text-xs font-mono">
                {jobsList.length} Active Jobs
              </Badge>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/30 border-b border-border/50 text-muted-foreground font-semibold font-mono">
                  <tr>
                    <th className="py-2.5 px-3">Job ID</th>
                    <th className="py-2.5 px-3">Job Name</th>
                    <th className="py-2.5 px-3">Trigger / Interval</th>
                    <th className="py-2.5 px-3">Next Run Time</th>
                    <th className="py-2.5 px-3 text-center">Status</th>
                    <th className="py-2.5 px-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40 text-foreground font-mono">
                  {jobsList.map((job: SchedulerJobItem) => (
                    <tr key={job.job_id} className="hover:bg-muted/20 transition-colors">
                      <td className="py-2.5 px-3 font-semibold text-primary">{job.job_id}</td>
                      <td className="py-2.5 px-3 font-medium font-sans">{job.name}</td>
                      <td className="py-2.5 px-3 text-muted-foreground">
                        {job.interval_seconds ? `Every ${job.interval_seconds}s` : job.trigger_type}
                      </td>
                      <td className="py-2.5 px-3 text-muted-foreground">
                        {job.next_run_time ? new Date(job.next_run_time).toLocaleTimeString() : 'On Demand / Event'}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <Badge
                          variant={job.is_paused ? 'warning' : 'success'}
                          className="text-[10px] py-0 px-1 font-bold"
                        >
                          {job.is_paused ? 'PAUSED' : 'ACTIVE'}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleTriggerJob(job.job_id)}
                          disabled={triggeringJob === job.job_id}
                          className="text-[11px] h-6 px-2 gap-1 border-primary/40 text-primary hover:bg-primary/10"
                        >
                          <Play className="w-3 h-3" />
                          {triggeringJob === job.job_id ? 'Running...' : 'Run Now'}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Recent Execution Logs */}
          <Card className="p-4 bg-card/60 border-border/70 space-y-3">
            <div className="flex items-center justify-between border-b border-border/40 pb-2">
              <h3 className="text-sm font-bold text-foreground">Recent Job Execution History Logs</h3>
              <span className="text-xs text-muted-foreground font-mono">Latest 20 cycles</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-muted/30 border-b border-border/50 text-muted-foreground font-semibold font-mono">
                  <tr>
                    <th className="py-2 px-2.5">Job Name</th>
                    <th className="py-2 px-2.5">Status</th>
                    <th className="py-2 px-2.5">Triggered By</th>
                    <th className="py-2 px-2.5">Started At</th>
                    <th className="py-2 px-2.5 text-right">Duration</th>
                    <th className="py-2 px-2.5 text-right">Items Processed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40 text-foreground font-mono">
                  {jobLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-muted/20">
                      <td className="py-2 px-2.5 font-medium">{log.job_name}</td>
                      <td className="py-2 px-2.5">
                        <Badge
                          variant={log.status === 'SUCCESS' ? 'success' : 'destructive'}
                          className="text-[9px] py-0 px-1 font-bold"
                        >
                          {log.status}
                        </Badge>
                      </td>
                      <td className="py-2 px-2.5 text-muted-foreground">{log.triggered_by}</td>
                      <td className="py-2 px-2.5 text-muted-foreground">
                        {new Date(log.started_at).toLocaleTimeString()}
                      </td>
                      <td className="py-2 px-2.5 text-right text-muted-foreground">{log.duration_ms || 0}ms</td>
                      <td className="py-2 px-2.5 text-right font-bold text-primary">{log.items_processed}</td>
                    </tr>
                  ))}
                  {jobLogs.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-6 text-center text-muted-foreground">
                        No recent job logs recorded.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
