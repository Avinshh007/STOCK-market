import React, { useState, useEffect, useCallback } from 'react'
import {
  ShieldAlert,
  AlertTriangle,
  Play,
  Pause,
  RefreshCw,
  CheckCircle2,
  Clock,
  Sliders,
  Zap,
  Power,
  Unlock,
  AlertCircle,
  Filter,
  Check,
  Ban,
  Shield,
  Gauge,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import type {
  AlertEventItem,
  AlertListResponse,
  AlertStatsResponse,
  AlertStatusResponse,
  AlertSchedulerStatusResponse,
} from '@/types/alerts'
import type {
  RiskProfileItem,
  RiskLimitUsageResponse,
  SafetyControlStatusResponse,
  RiskAssessmentResponse,
  RiskStatusResponse,
} from '@/types/risk'

type MasterTab = 'alerts' | 'risk' | 'safety'

export const AlertsAndRisk: React.FC = () => {
  const [activeTab, setActiveTab] = useState<MasterTab>('alerts')

  // Operational Loading / Error states
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)

  // ==========================================
  // TAB 1: ALERTS MANAGEMENT STATES
  // ==========================================
  const [alertsList, setAlertsList] = useState<AlertEventItem[]>([])
  const [totalAlerts, setTotalAlerts] = useState<number>(0)
  const [alertPage, setAlertPage] = useState<number>(1)
  const [alertStats, setAlertStats] = useState<AlertStatsResponse | null>(null)
  const [alertStatus, setAlertStatus] = useState<AlertStatusResponse | null>(null)
  const [schedulerStatus, setSchedulerStatus] = useState<AlertSchedulerStatusResponse | null>(null)

  // Alert Filters
  const [filterSeverity, setFilterSeverity] = useState<string>('ALL')
  const [filterState, setFilterState] = useState<string>('ALL')
  const [filterCategory, setFilterCategory] = useState<string>('ALL')

  // ==========================================
  // TAB 2: RISK MANAGEMENT STATES
  // ==========================================
  const [riskProfile, setRiskProfile] = useState<RiskProfileItem | null>(null)
  const [riskLimits, setRiskLimits] = useState<RiskLimitUsageResponse | null>(null)
  const [riskStatus, setRiskStatus] = useState<RiskStatusResponse | null>(null)

  // Risk Profile Edit Modal State
  const [isEditProfileOpen, setIsEditProfileOpen] = useState<boolean>(false)
  const [editCapital, setEditCapital] = useState<number>(10000000)
  const [editRiskPerTrade, setEditRiskPerTrade] = useState<number>(0.5)
  const [editMaxDailyLoss, setEditMaxDailyLoss] = useState<number>(5.0)
  const [editMaxOpenPositions, setEditMaxOpenPositions] = useState<number>(5)
  const [savingProfile, setSavingProfile] = useState<boolean>(false)

  // Hypothetical Pre-Trade Evaluator State
  const [propSymbol, setPropSymbol] = useState<string>('NIFTY 50')
  const [propDirection, setPropDirection] = useState<'BUY' | 'SELL'>('BUY')
  const [propEntryPrice, setPropEntryPrice] = useState<number>(24950.0)
  const [propStopLoss, setPropStopLoss] = useState<number>(24850.0)
  const [propTarget, setPropTarget] = useState<number>(25150.0)
  const [evaluatingProposal, setEvaluatingProposal] = useState<boolean>(false)
  const [assessmentResult, setAssessmentResult] = useState<RiskAssessmentResponse | null>(null)

  // ==========================================
  // TAB 3: SAFETY & KILL SWITCH STATES
  // ==========================================
  const [safetyStatus, setSafetyStatus] = useState<SafetyControlStatusResponse | null>(null)
  const [isKillModalOpen, setIsKillModalOpen] = useState<boolean>(false)
  const [isResumeModalOpen, setIsResumeModalOpen] = useState<boolean>(false)
  const [killReason, setKillReason] = useState<string>('')
  const [resumeAcknowledgement, setResumeAcknowledgement] = useState<string>('')
  const [resumeReason, setResumeReason] = useState<string>('')
  const [executingSafetyAction, setExecutingSafetyAction] = useState<boolean>(false)

  // Format Helper
  const formatNum = (val: number | null | undefined, decimals: number = 2) => {
    if (val === null || val === undefined || isNaN(val)) return '—'
    return val.toLocaleString('en-IN', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  }

  // ==========================================
  // DATA FETCHING FUNCTIONS
  // ==========================================

  // 1. Fetch Alerts Data
  const fetchAlertsData = useCallback(async (page: number, sev: string, st: string, cat: string) => {
    try {
      const params: Record<string, unknown> = { page, page_size: 15 }
      if (sev !== 'ALL') params.severity = sev
      if (st !== 'ALL') params.state = st
      if (cat !== 'ALL') params.category = cat

      const [listResp, statsResp, statusResp, schedResp] = await Promise.all([
        apiClient.get<AlertListResponse>('/alerts/history', { params }),
        apiClient.get<AlertStatsResponse>('/alerts/stats'),
        apiClient.get<AlertStatusResponse>('/alerts/status'),
        apiClient.get<AlertSchedulerStatusResponse>('/alerts/scheduler/status'),
      ])

      setAlertsList(listResp.data.alerts)
      setTotalAlerts(listResp.data.total_count)
      setAlertStats(statsResp.data)
      setAlertStatus(statusResp.data)
      setSchedulerStatus(schedResp.data)
    } catch (err) {
      console.error('Failed to load alerts data:', err)
    }
  }, [])

  // 2. Fetch Risk & Safety Data
  const fetchRiskAndSafetyData = useCallback(async () => {
    try {
      const [profResp, limResp, riskStatResp, safeResp] = await Promise.all([
        apiClient.get<RiskProfileItem>('/risk/profile'),
        apiClient.get<RiskLimitUsageResponse>('/risk/limits'),
        apiClient.get<RiskStatusResponse>('/risk/status'),
        apiClient.get<SafetyControlStatusResponse>('/safety/status'),
      ])

      setRiskProfile(profResp.data)
      setEditCapital(profResp.data.simulated_capital)
      setEditRiskPerTrade(profResp.data.risk_per_trade_pct)
      setEditMaxDailyLoss(profResp.data.max_daily_loss_pct)
      setEditMaxOpenPositions(profResp.data.max_open_positions)

      setRiskLimits(limResp.data)
      setRiskStatus(riskStatResp.data)
      setSafetyStatus(safeResp.data)
    } catch (err) {
      console.error('Failed to load risk and safety data:', err)
    }
  }, [])

  // Refresh All Data
  const refreshAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    await Promise.all([
      fetchAlertsData(alertPage, filterSeverity, filterState, filterCategory),
      fetchRiskAndSafetyData(),
    ])
    setLoading(false)
  }, [alertPage, filterSeverity, filterState, filterCategory, fetchAlertsData, fetchRiskAndSafetyData])

  useEffect(() => {
    refreshAll()
  }, [refreshAll])

  // Clear action notifications after 4 seconds
  useEffect(() => {
    if (actionSuccess) {
      const timer = setTimeout(() => setActionSuccess(null), 4000)
      return () => clearTimeout(timer)
    }
  }, [actionSuccess])

  // ==========================================
  // TAB 1 ACTIONS (ALERTS & SCHEDULER)
  // ==========================================
  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      await apiClient.post(`/alerts/${alertId}/acknowledge`, {
        operator: 'admin',
        note: 'Acknowledged via React Alerts Center',
      })
      setActionSuccess(`Alert ${alertId} acknowledged successfully.`)
      fetchAlertsData(alertPage, filterSeverity, filterState, filterCategory)
    } catch (err) {
      console.error('Failed to acknowledge alert:', err)
      setError(`Failed to acknowledge alert ${alertId}.`)
    }
  }

  const handleResolveAlert = async (alertId: string, targetState: 'RESOLVED' | 'INVALIDATED') => {
    try {
      await apiClient.post(`/alerts/${alertId}/resolve`, {
        target_state: targetState,
        reason: 'Resolved via Operator Control Panel',
        operator: 'admin',
      })
      setActionSuccess(`Alert ${alertId} set to ${targetState}.`)
      fetchAlertsData(alertPage, filterSeverity, filterState, filterCategory)
    } catch (err) {
      console.error('Failed to resolve alert:', err)
      setError(`Failed to update alert state.`)
    }
  }

  const handleSnoozeAlert = async (alertId: string, durationMinutes: number = 30) => {
    try {
      await apiClient.post(`/alerts/${alertId}/snooze`, {
        snooze_duration_minutes: durationMinutes,
        operator: 'admin',
        reason: 'Snoozed by operator',
      })
      setActionSuccess(`Alert ${alertId} snoozed for ${durationMinutes} minutes.`)
      fetchAlertsData(alertPage, filterSeverity, filterState, filterCategory)
    } catch (err) {
      console.error('Failed to snooze alert:', err)
      setError(`Failed to snooze alert.`)
    }
  }

  const handleToggleScheduler = async (pause: boolean) => {
    try {
      if (pause) {
        await apiClient.post('/alerts/scheduler/pause', { reason: 'Operator requested pause' })
        setActionSuccess('Background Alert Scanner paused.')
      } else {
        await apiClient.post('/alerts/scheduler/resume', { reason: 'Operator requested resume' })
        setActionSuccess('Background Alert Scanner resumed.')
      }
      fetchAlertsData(alertPage, filterSeverity, filterState, filterCategory)
    } catch (err) {
      console.error('Failed to toggle scheduler:', err)
      setError('Scheduler toggle failed.')
    }
  }

  const handleTriggerManualScan = async () => {
    try {
      const resp = await apiClient.post('/alerts/scheduler/trigger', { force: true })
      setActionSuccess(`Manual scan complete: ${resp.data.alerts_dispatched || 0} alerts dispatched.`)
      fetchAlertsData(alertPage, filterSeverity, filterState, filterCategory)
    } catch (err) {
      console.error('Failed to trigger scan:', err)
      setError('Manual scan trigger failed.')
    }
  }

  // ==========================================
  // TAB 2 ACTIONS (RISK MANAGEMENT)
  // ==========================================
  const handleSaveRiskProfile = async () => {
    try {
      setSavingProfile(true)
      await apiClient.put('/risk/profile', {
        simulated_capital: editCapital,
        risk_per_trade_pct: editRiskPerTrade,
        max_daily_loss_pct: editMaxDailyLoss,
        max_open_positions: editMaxOpenPositions,
      })
      setActionSuccess('Risk Profile parameters updated successfully.')
      setIsEditProfileOpen(false)
      fetchRiskAndSafetyData()
    } catch (err) {
      console.error('Failed to update risk profile:', err)
      setError('Failed to update risk profile.')
    } finally {
      setSavingProfile(false)
    }
  }

  const handleAssessHypotheticalTrade = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      setEvaluatingProposal(true)
      const payload = {
        symbol: propSymbol,
        market_segment: 'NSE_EQUITY_INTRADAY',
        direction: propDirection,
        proposed_entry_price: propEntryPrice,
        stop_loss_price: propStopLoss,
        target_price: propTarget,
        context_notes: 'Evaluated in React Pre-Trade Risk Center',
      }
      const resp = await apiClient.post<RiskAssessmentResponse>('/risk/assess', payload)
      setAssessmentResult(resp.data)
      setActionSuccess('Independent risk assessment calculated.')
    } catch (err) {
      console.error('Pre-trade risk assessment failed:', err)
      setError('Risk assessment failed. Ensure valid prices and stop-loss levels.')
    } finally {
      setEvaluatingProposal(false)
    }
  }

  // ==========================================
  // TAB 3 ACTIONS (SAFETY & KILL SWITCH)
  // ==========================================
  const handleActivateKillSwitch = async () => {
    if (!killReason.trim() || killReason.length < 5) {
      setError('Mandatory detailed reason (min 5 chars) is required to trip kill switch.')
      return
    }
    try {
      setExecutingSafetyAction(true)
      await apiClient.post('/safety/kill-switch', {
        operator: 'admin',
        reason: killReason,
      })
      setActionSuccess('EMERGENCY KILL SWITCH ENGAGED. All operations frozen.')
      setIsKillModalOpen(false)
      setKillReason('')
      fetchRiskAndSafetyData()
    } catch (err) {
      console.error('Kill switch engagement failed:', err)
      setError('Kill switch engagement failed.')
    } finally {
      setExecutingSafetyAction(false)
    }
  }

  const handleResumeOperations = async () => {
    if (resumeAcknowledgement.trim() !== 'I confirm safety checks passed') {
      setError('You must type exact acknowledgement text: "I confirm safety checks passed"')
      return
    }
    if (!resumeReason.trim() || resumeReason.length < 5) {
      setError('Detailed justification is required to resume operations.')
      return
    }
    try {
      setExecutingSafetyAction(true)
      await apiClient.post('/safety/resume', {
        operator: 'admin',
        acknowledgement: resumeAcknowledgement,
        reason: resumeReason,
      })
      setActionSuccess('Operations manually resumed. Kill switch deactivated.')
      setIsResumeModalOpen(false)
      setResumeAcknowledgement('')
      setResumeReason('')
      fetchRiskAndSafetyData()
    } catch (err) {
      console.error('Resume operations failed:', err)
      setError('Resume operations failed.')
    } finally {
      setExecutingSafetyAction(false)
    }
  }

  const handleToggleSafetyFlag = async (flag: 'pause_all_alerts' | 'pause_opportunity_alerts' | 'pause_risk_assessment') => {
    if (!safetyStatus) return
    try {
      const nextVal = !safetyStatus[flag]
      await apiClient.post('/safety/controls', {
        [flag]: nextVal,
        operator: 'admin',
        reason: `Operator toggled ${flag}`,
      })
      setActionSuccess(`Safety flag ${flag} toggled to ${nextVal}.`)
      fetchRiskAndSafetyData()
    } catch (err) {
      console.error('Failed to toggle safety flag:', err)
      setError('Failed to toggle safety flag.')
    }
  }

  // Severity badge helper
  const getSeverityBadgeVariant = (sev: string): 'destructive' | 'warning' | 'primary' | 'neutral' => {
    switch (sev?.toUpperCase()) {
      case 'CRITICAL':
        return 'destructive'
      case 'HIGH':
        return 'warning'
      case 'MEDIUM':
        return 'primary'
      default:
        return 'neutral'
    }
  }

  // State badge helper
  const getStateBadgeVariant = (state: string): 'success' | 'destructive' | 'warning' | 'primary' | 'neutral' => {
    switch (state?.toUpperCase()) {
      case 'CONFIRMED_ALERT':
        return 'warning'
      case 'ACKNOWLEDGED':
        return 'primary'
      case 'RESOLVED':
        return 'success'
      case 'INVALIDATED':
      case 'EXPIRED':
        return 'destructive'
      default:
        return 'neutral'
    }
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* 1. Master Header & Safety Kill Switch Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-border/40 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <div
              className={`p-2 rounded-lg border ${
                safetyStatus?.is_kill_switch_active
                  ? 'bg-rose-500/20 text-rose-400 border-rose-500/40 animate-pulse'
                  : 'bg-primary/10 text-primary border-primary/20'
              }`}
            >
              <ShieldAlert className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-foreground">
                  Alerts, Risk Center & Safety Controls
                </h1>
                <Badge variant="outline" className="border-primary/40 text-primary text-xs">
                  Modules 15 & 16
                </Badge>
                {safetyStatus?.is_kill_switch_active ? (
                  <Badge variant="destructive" className="text-xs animate-bounce font-bold">
                    KILL SWITCH ACTIVE
                  </Badge>
                ) : (
                  <Badge variant="success" className="text-xs font-mono">
                    SAFETY NORMAL
                  </Badge>
                )}
                <Badge variant="warning" className="text-xs">
                  SIMULATED_NO_BROKER
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                Real-time opportunity alerting, pre-trade risk evaluation (12 gates), and emergency safety kill-switch controls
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
            Refresh
          </Button>

          {safetyStatus?.is_kill_switch_active ? (
            <Button
              size="sm"
              onClick={() => setIsResumeModalOpen(true)}
              className="text-xs h-8 gap-1.5 bg-emerald-600 hover:bg-emerald-500 text-white font-bold shadow"
            >
              <Unlock className="w-3.5 h-3.5" />
              Resume Operations
            </Button>
          ) : (
            <Button
              size="sm"
              onClick={() => setIsKillModalOpen(true)}
              className="text-xs h-8 gap-1.5 bg-rose-600 hover:bg-rose-500 text-white font-bold shadow"
            >
              <Power className="w-3.5 h-3.5" />
              Emergency Kill Switch
            </Button>
          )}
        </div>
      </div>

      {/* Mandatory Non-Broker Execution Disclaimer */}
      <div className="bg-amber-950/20 border border-amber-500/30 rounded-lg p-3 text-xs text-amber-200/90 flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div className="leading-relaxed">
          <span className="font-semibold text-amber-300">NOTICE: </span>
          Alerts reflect deterministic rule confluences and pre-trade risk evaluations on simulated data. The risk gate strictly assesses hypothetical positions. Approval NEVER triggers live broker orders or executes real-money trades.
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

      {/* 2. Top Module Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-border/50 pb-2">
        <button
          onClick={() => setActiveTab('alerts')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'alerts'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <AlertCircle className="w-3.5 h-3.5" />
          Opportunity & System Alerts ({totalAlerts})
        </button>

        <button
          onClick={() => setActiveTab('risk')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'risk'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Gauge className="w-3.5 h-3.5" />
          Risk Limits & Pre-Trade Evaluator
        </button>

        <button
          onClick={() => setActiveTab('safety')}
          className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-md transition-all ${
            activeTab === 'safety'
              ? 'bg-primary/10 text-primary border border-primary/20 shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-muted/30'
          }`}
        >
          <Power className="w-3.5 h-3.5" />
          Emergency Safety & Kill Switch
          {safetyStatus?.is_kill_switch_active && (
            <span className="w-2 h-2 rounded-full bg-rose-500 animate-pulse" />
          )}
        </button>
      </div>

      {/* =========================================================================
          TAB 1: OPPORTUNITY & SYSTEM ALERTS (MODULE 15)
          ========================================================================= */}
      {activeTab === 'alerts' && (
        <div className="space-y-4">
          {/* Scheduler Controls Bar */}
          <Card className="p-3.5 bg-card/60 border-border/70 flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1.5">
                <span
                  className={`w-2 h-2 rounded-full ${
                    schedulerStatus?.is_running && !schedulerStatus?.is_paused ? 'bg-emerald-400' : 'bg-amber-400'
                  }`}
                />
                <span className="text-xs font-bold text-foreground">
                  Scanner: {schedulerStatus?.is_paused ? 'PAUSED' : 'ACTIVE'}
                </span>
              </div>
              <span className="text-muted-foreground text-xs">•</span>
              <span className="text-xs text-muted-foreground font-mono">
                Interval: {schedulerStatus?.interval_seconds || 30}s
              </span>
              <span className="text-muted-foreground text-xs">•</span>
              <span className="text-xs text-muted-foreground font-mono">
                Executed: {schedulerStatus?.execution_count || 0} cycles
              </span>
            </div>

            <div className="flex items-center gap-2">
              {schedulerStatus?.is_paused ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleToggleScheduler(false)}
                  className="text-xs h-7 gap-1 border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/10"
                >
                  <Play className="w-3 h-3" />
                  Resume Scanner
                </Button>
              ) : (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleToggleScheduler(true)}
                  className="text-xs h-7 gap-1 border-amber-500/40 text-amber-400 hover:bg-amber-500/10"
                >
                  <Pause className="w-3 h-3" />
                  Pause Scanner
                </Button>
              )}

              <Button
                size="sm"
                onClick={handleTriggerManualScan}
                className="text-xs h-7 gap-1 bg-primary text-primary-foreground font-medium"
              >
                <Zap className="w-3 h-3" />
                Scan Now
              </Button>
            </div>
          </Card>

          {/* Stats Summary Bar */}
          {alertStats && (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3 text-center">
              <div className="p-2.5 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Total Generated</span>
                <span className="text-lg font-bold font-mono text-foreground">{alertStats.total_alerts_generated}</span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Confirmed Active</span>
                <span className="text-lg font-bold font-mono text-amber-400">{alertStats.active_confirmed_alerts}</span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Acknowledged</span>
                <span className="text-lg font-bold font-mono text-blue-400">{alertStats.acknowledged_alerts}</span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Snoozed</span>
                <span className="text-lg font-bold font-mono text-muted-foreground">{alertStats.snoozed_alerts}</span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Resolved</span>
                <span className="text-lg font-bold font-mono text-emerald-400">{alertStats.resolved_alerts}</span>
              </div>

              <div className="p-2.5 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Expired / Invalid</span>
                <span className="text-lg font-bold font-mono text-rose-400">
                  {alertStats.expired_alerts + alertStats.invalidated_alerts}
                </span>
              </div>
            </div>
          )}

          {/* Filter Strip */}
          <div className="flex flex-wrap items-center gap-3 bg-card/40 border border-border/50 p-2.5 rounded-lg text-xs">
            <span className="text-muted-foreground font-semibold flex items-center gap-1">
              <Filter className="w-3.5 h-3.5" />
              Filters:
            </span>

            {/* Severity Filter */}
            <div className="flex items-center gap-1">
              <span className="text-muted-foreground">Severity:</span>
              <select
                value={filterSeverity}
                onChange={(e) => {
                  setFilterSeverity(e.target.value)
                  setAlertPage(1)
                }}
                className="bg-muted/40 border border-border rounded px-2 py-1 text-foreground font-mono focus:outline-none"
              >
                <option value="ALL">ALL</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>
            </div>

            {/* State Filter */}
            <div className="flex items-center gap-1">
              <span className="text-muted-foreground">State:</span>
              <select
                value={filterState}
                onChange={(e) => {
                  setFilterState(e.target.value)
                  setAlertPage(1)
                }}
                className="bg-muted/40 border border-border rounded px-2 py-1 text-foreground font-mono focus:outline-none"
              >
                <option value="ALL">ALL</option>
                <option value="CONFIRMED_ALERT">CONFIRMED</option>
                <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
                <option value="SNOOZED">SNOOZED</option>
                <option value="RESOLVED">RESOLVED</option>
                <option value="EXPIRED">EXPIRED</option>
                <option value="INVALIDATED">INVALIDATED</option>
              </select>
            </div>

            {/* Category Filter */}
            <div className="flex items-center gap-1">
              <span className="text-muted-foreground">Category:</span>
              <select
                value={filterCategory}
                onChange={(e) => {
                  setFilterCategory(e.target.value)
                  setAlertPage(1)
                }}
                className="bg-muted/40 border border-border rounded px-2 py-1 text-foreground font-mono focus:outline-none"
              >
                <option value="ALL">ALL</option>
                <option value="MARKET_BIAS">MARKET_BIAS</option>
                <option value="TECHNICAL">TECHNICAL</option>
                <option value="MARKET_STRUCTURE">MARKET_STRUCTURE</option>
                <option value="OPTIONS">OPTIONS</option>
                <option value="NEWS_EVENT">NEWS_EVENT</option>
                <option value="DATA_SAFETY">DATA_SAFETY</option>
              </select>
            </div>

            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setFilterSeverity('ALL')
                setFilterState('ALL')
                setFilterCategory('ALL')
                setAlertPage(1)
              }}
              className="text-xs h-7 ml-auto"
            >
              Reset Filters
            </Button>
          </div>

          {/* Alerts Cards List */}
          <div className="space-y-3">
            {alertsList.map((alert: AlertEventItem) => (
              <Card
                key={alert.alert_id}
                className="p-4 bg-card/60 border-border/70 hover:border-primary/40 transition-all space-y-3"
              >
                {/* Header Row */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/30 pb-2.5">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm text-foreground">{alert.symbol}</span>
                    <Badge variant={getSeverityBadgeVariant(alert.severity)} className="text-[10px] py-0 px-1.5 font-bold">
                      {alert.severity}
                    </Badge>
                    <Badge variant={getStateBadgeVariant(alert.state)} className="text-[10px] py-0 px-1.5 font-bold">
                      {alert.state}
                    </Badge>
                    <Badge variant="outline" className="text-[10px] py-0 px-1 font-mono uppercase">
                      {alert.category}
                    </Badge>
                    {alert.direction && alert.direction !== 'NEUTRAL' && (
                      <Badge
                        variant={alert.direction === 'BULLISH' ? 'success' : 'destructive'}
                        className="text-[10px] py-0 px-1"
                      >
                        {alert.direction}
                      </Badge>
                    )}
                  </div>

                  <div className="flex items-center gap-2 text-xs font-mono text-muted-foreground">
                    <span className="text-foreground font-bold">₹{formatNum(alert.reference_price, 2)}</span>
                    <span>•</span>
                    <span>{new Date(alert.detection_timestamp).toLocaleTimeString()}</span>
                  </div>
                </div>

                {/* Description & Trigger */}
                <div className="space-y-1.5">
                  <div className="text-xs font-semibold text-foreground flex items-center gap-1.5">
                    <Zap className="w-3.5 h-3.5 text-amber-400" />
                    <span>{alert.trigger_type}</span>
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">
                    {alert.trigger_description}
                  </p>
                </div>

                {/* Supporting Evidence Chips */}
                {alert.supporting_evidence && alert.supporting_evidence.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    {alert.supporting_evidence.map((ev, idx) => (
                      <span key={idx} className="text-[10px] font-mono bg-muted/40 text-muted-foreground px-2 py-0.5 rounded border border-border/40">
                        {ev}
                      </span>
                    ))}
                  </div>
                )}

                {/* Footer Action Buttons */}
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border/30">
                  <div className="text-[10px] text-muted-foreground font-mono">
                    ID: <strong>{alert.alert_id}</strong>
                  </div>

                  <div className="flex items-center gap-1.5">
                    {alert.state === 'CONFIRMED_ALERT' && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleAcknowledgeAlert(alert.alert_id)}
                        className="text-[11px] h-6 px-2 gap-1 border-blue-500/40 text-blue-400 hover:bg-blue-500/10"
                      >
                        <Check className="w-3 h-3" />
                        Acknowledge
                      </Button>
                    )}

                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleSnoozeAlert(alert.alert_id, 30)}
                      className="text-[11px] h-6 px-2 gap-1 text-muted-foreground hover:bg-muted/40"
                    >
                      <Clock className="w-3 h-3" />
                      Snooze 30m
                    </Button>

                    {alert.state !== 'RESOLVED' && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleResolveAlert(alert.alert_id, 'RESOLVED')}
                        className="text-[11px] h-6 px-2 gap-1 border-emerald-500/40 text-emerald-400 hover:bg-emerald-500/10"
                      >
                        <CheckCircle2 className="w-3 h-3" />
                        Resolve
                      </Button>
                    )}

                    {alert.state !== 'INVALIDATED' && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleResolveAlert(alert.alert_id, 'INVALIDATED')}
                        className="text-[11px] h-6 px-2 gap-1 border-rose-500/40 text-rose-400 hover:bg-rose-500/10"
                      >
                        <Ban className="w-3 h-3" />
                        Invalidate
                      </Button>
                    )}
                  </div>
                </div>
              </Card>
            ))}

            {alertsList.length === 0 && (
              <Card className="p-12 text-center text-xs text-muted-foreground">
                No alert events matching the selected filters.
              </Card>
            )}
          </div>

          {/* Pagination */}
          {totalAlerts > 15 && (
            <div className="flex items-center justify-between text-xs font-mono text-muted-foreground pt-3 border-t border-border/40">
              <span>
                Page {alertPage} of {Math.ceil(totalAlerts / 15)} ({totalAlerts} total alerts)
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={alertPage <= 1}
                  onClick={() => setAlertPage((prev) => Math.max(1, prev - 1))}
                  className="text-xs h-7"
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={alertPage >= Math.ceil(totalAlerts / 15)}
                  onClick={() => setAlertPage((prev) => prev + 1)}
                  className="text-xs h-7"
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* =========================================================================
          TAB 2: RISK MANAGEMENT & GUARDRAILS (MODULE 16)
          ========================================================================= */}
      {activeTab === 'risk' && (
        <div className="space-y-6">
          {/* Daily Risk Utilization Strip */}
          {riskLimits && (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3 text-center">
              <div className="p-3 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Daily Sim P&L</span>
                <span
                  className={`text-lg font-bold font-mono ${
                    riskLimits.simulated_realized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {riskLimits.simulated_realized_pnl >= 0
                    ? `+₹${formatNum(riskLimits.simulated_realized_pnl, 2)}`
                    : `₹${formatNum(riskLimits.simulated_realized_pnl, 2)}`}
                </span>
                <span className="text-[10px] text-muted-foreground font-mono block">
                  {riskLimits.total_trades_count} Trades Today
                </span>
              </div>

              <div className="p-3 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Remaining Loss Allowance</span>
                <span className="text-lg font-bold font-mono text-emerald-400">
                  ₹{formatNum(riskLimits.remaining_daily_loss_allowance, 2)}
                </span>
                <span className="text-[10px] text-muted-foreground font-mono block">
                  {riskLimits.is_loss_limit_reached ? 'LIMIT BREACHED' : 'BUDGET ACTIVE'}
                </span>
              </div>

              <div className="p-3 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Gross Exposure</span>
                <span className="text-lg font-bold font-mono text-primary">
                  ₹{formatNum(riskLimits.current_total_exposure, 0)}
                </span>
                <span className="text-[10px] text-muted-foreground font-mono block">Notional Portfolio</span>
              </div>

              <div className="p-3 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Open Positions</span>
                <span className="text-lg font-bold font-mono text-foreground">
                  {riskLimits.current_open_positions_count} / {riskProfile?.max_open_positions || 5}
                </span>
                <span className="text-[10px] text-muted-foreground font-mono block">Concurrent Limits</span>
              </div>

              <div className="p-3 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Consecutive Losses</span>
                <span
                  className={`text-lg font-bold font-mono ${
                    riskLimits.consecutive_losses > 0 ? 'text-rose-400' : 'text-emerald-400'
                  }`}
                >
                  {riskLimits.consecutive_losses} / {riskProfile?.max_consecutive_losses || 3}
                </span>
                <span className="text-[10px] text-muted-foreground font-mono block">Cooldown Trigger</span>
              </div>

              <div className="p-3 rounded-lg bg-card/60 border border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase tracking-wider block">Lockout Status</span>
                <Badge
                  variant={riskLimits.is_lockout_active ? 'destructive' : 'success'}
                  className="mt-1 text-xs font-bold"
                >
                  {riskLimits.is_lockout_active ? 'LOCKOUT ENGAGED' : 'TRADING ACTIVE'}
                </Badge>
                <span className="text-[10px] text-muted-foreground font-mono block mt-1">
                  {riskLimits.lockout_until ? `Until ${new Date(riskLimits.lockout_until).toLocaleTimeString()}` : 'No Lockout'}
                </span>
              </div>
            </div>
          )}

          {/* Active Risk Profile Parameters Card */}
          {riskProfile && (
            <Card className="p-4 bg-card/60 border-border/70 space-y-4">
              <div className="flex items-center justify-between border-b border-border/40 pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-sm font-bold text-foreground">
                      Active Risk Configuration Profile: {riskProfile.profile_name}
                    </h3>
                    <Badge variant="outline" className="text-[10px] font-mono">
                      Module 16
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Independent guardrails governing simulated position sizing, loss budgets, and execution blackout windows
                  </p>
                </div>

                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => setIsEditProfileOpen(true)}
                  className="text-xs h-8 gap-1.5"
                >
                  <Sliders className="w-3.5 h-3.5" />
                  Edit Parameters
                </Button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4 text-xs font-mono">
                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Simulated Capital Base</span>
                  <span className="text-sm font-bold text-foreground">₹{formatNum(riskProfile.simulated_capital, 0)}</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Max Risk Per Trade</span>
                  <span className="text-sm font-bold text-foreground">{riskProfile.risk_per_trade_pct}%</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Max Daily Loss Budget</span>
                  <span className="text-sm font-bold text-rose-400">{riskProfile.max_daily_loss_pct}%</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Min Acceptable R:R</span>
                  <span className="text-sm font-bold text-emerald-400">{riskProfile.min_reward_to_risk}:1</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Max Open Positions</span>
                  <span className="text-sm font-bold text-foreground">{riskProfile.max_open_positions}</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Max Total Exposure</span>
                  <span className="text-sm font-bold text-foreground">{riskProfile.max_total_exposure_pct}%</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">Consecutive Loss Lockout</span>
                  <span className="text-sm font-bold text-foreground">{riskProfile.max_consecutive_losses} losses ({riskProfile.loss_cooldown_minutes}m)</span>
                </div>

                <div className="p-2.5 rounded bg-muted/15 border border-border/30">
                  <span className="text-muted-foreground block text-[10px]">News Blackout Window</span>
                  <span className="text-sm font-bold text-foreground">{riskProfile.event_blackout_minutes} mins</span>
                </div>
              </div>
            </Card>
          )}

          {/* Hypothetical Pre-Trade Independent Risk Evaluator */}
          <Card className="p-4 bg-card/60 border-border/70 space-y-4">
            <div className="border-b border-border/40 pb-2.5">
              <h3 className="text-sm font-bold text-foreground flex items-center gap-1.5">
                <Shield className="w-4 h-4 text-primary" />
                Pre-Trade Independent Risk Gate Evaluator (12 Gates)
              </h3>
              <p className="text-xs text-muted-foreground">
                Simulates pre-trade gate validation (position sizing, risk-to-reward, exposure budget) without submitting broker orders
              </p>
            </div>

            <form onSubmit={handleAssessHypotheticalTrade} className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-6 gap-3 items-end">
              <div className="space-y-1.5">
                <label className="text-[11px] font-semibold text-muted-foreground block">Symbol</label>
                <select
                  value={propSymbol}
                  onChange={(e) => setPropSymbol(e.target.value)}
                  className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-medium focus:outline-none focus:border-primary"
                >
                  <option value="NIFTY 50">NIFTY 50</option>
                  <option value="BANK NIFTY">BANK NIFTY</option>
                  <option value="FINNIFTY">FINNIFTY</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-[11px] font-semibold text-muted-foreground block">Direction</label>
                <select
                  value={propDirection}
                  onChange={(e) => setPropDirection(e.target.value as 'BUY' | 'SELL')}
                  className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-medium focus:outline-none focus:border-primary"
                >
                  <option value="BUY">BUY (Long)</option>
                  <option value="SELL">SELL (Short)</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-[11px] font-semibold text-muted-foreground block">Entry Price (₹)</label>
                <input
                  type="number"
                  value={propEntryPrice}
                  onChange={(e) => setPropEntryPrice(Number(e.target.value))}
                  step={0.5}
                  className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-mono focus:outline-none focus:border-primary"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-[11px] font-semibold text-muted-foreground block">Stop Loss (₹)</label>
                <input
                  type="number"
                  value={propStopLoss}
                  onChange={(e) => setPropStopLoss(Number(e.target.value))}
                  step={0.5}
                  className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-mono focus:outline-none focus:border-primary"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-[11px] font-semibold text-muted-foreground block">Target (₹)</label>
                <input
                  type="number"
                  value={propTarget}
                  onChange={(e) => setPropTarget(Number(e.target.value))}
                  step={0.5}
                  className="w-full text-xs bg-muted/40 border border-border rounded px-2.5 py-1.5 text-foreground font-mono focus:outline-none focus:border-primary"
                />
              </div>

              <div>
                <Button
                  type="submit"
                  disabled={evaluatingProposal}
                  className="w-full text-xs h-8 gap-1.5 bg-primary text-primary-foreground font-semibold"
                >
                  <Shield className="w-3.5 h-3.5" />
                  {evaluatingProposal ? 'Assessing...' : 'Assess Proposal'}
                </Button>
              </div>
            </form>

            {/* Assessment Result Output */}
            {assessmentResult && (
              <div
                className={`p-4 rounded-lg border space-y-3 ${
                  assessmentResult.is_approved
                    ? 'bg-emerald-950/20 border-emerald-500/40 text-emerald-300'
                    : 'bg-rose-950/20 border-rose-500/40 text-rose-300'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm uppercase tracking-wider">
                      Gate Decision: {assessmentResult.gate_decision}
                    </span>
                    <Badge variant={assessmentResult.is_approved ? 'success' : 'destructive'} className="text-xs">
                      {assessmentResult.is_approved ? 'APPROVED FOR PAPER' : 'REJECTED'}
                    </Badge>
                  </div>
                  <span className="text-xs font-mono opacity-80">
                    Assessment ID: {assessmentResult.assessment_id}
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono text-foreground">
                  <div className="p-2 rounded bg-card/60 border border-border/30">
                    <span className="text-muted-foreground block text-[10px]">Calculated Qty</span>
                    <span className="font-bold text-sm">{assessmentResult.calculated_quantity} units</span>
                  </div>

                  <div className="p-2 rounded bg-card/60 border border-border/30">
                    <span className="text-muted-foreground block text-[10px]">Reward-to-Risk</span>
                    <span className="font-bold text-sm text-emerald-400">
                      {formatNum(assessmentResult.reward_to_risk_ratio, 2)}:1
                    </span>
                  </div>

                  <div className="p-2 rounded bg-card/60 border border-border/30">
                    <span className="text-muted-foreground block text-[10px]">Max Monetary Loss</span>
                    <span className="font-bold text-sm text-rose-400">
                      ₹{formatNum(assessmentResult.max_monetary_loss, 2)}
                    </span>
                  </div>

                  <div className="p-2 rounded bg-card/60 border border-border/30">
                    <span className="text-muted-foreground block text-[10px]">Estimated Costs</span>
                    <span className="font-bold text-sm text-amber-400">
                      ₹{formatNum(assessmentResult.estimated_costs, 2)}
                    </span>
                  </div>
                </div>

                {assessmentResult.rejection_reasons && assessmentResult.rejection_reasons.length > 0 && (
                  <div className="space-y-1 pt-2 border-t border-border/30">
                    <span className="text-xs font-bold text-rose-400 block">Rejection Reasons:</span>
                    <ul className="list-disc pl-4 text-xs text-rose-300/90 space-y-0.5">
                      {assessmentResult.rejection_reasons.map((r, idx) => (
                        <li key={idx}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>
      )}

      {/* =========================================================================
          TAB 3: EMERGENCY SAFETY CONTROLS & KILL SWITCH
          ========================================================================= */}
      {activeTab === 'safety' && safetyStatus && (
        <div className="space-y-6">
          {/* Master Kill-Switch Hero Card */}
          <Card
            className={`p-6 border-2 transition-all space-y-4 ${
              safetyStatus.is_kill_switch_active
                ? 'bg-rose-950/30 border-rose-500/80'
                : 'bg-card/60 border-border/70'
            }`}
          >
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2.5">
                  <span className="text-lg font-extrabold text-foreground tracking-tight">
                    Emergency Safety Kill-Switch System
                  </span>
                  {safetyStatus.is_kill_switch_active ? (
                    <Badge variant="destructive" className="text-xs animate-bounce font-bold">
                      ACTIVATED / TRIPPED
                    </Badge>
                  ) : (
                    <Badge variant="success" className="text-xs font-bold font-mono">
                      DEACTIVATED / NORMAL
                    </Badge>
                  )}
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed max-w-2xl">
                  Immediately freezes all opportunity alert confirmation, halts automated scanning, and blocks all hypothetical paper risk approvals.
                </p>
              </div>

              {safetyStatus.is_kill_switch_active ? (
                <Button
                  size="lg"
                  onClick={() => setIsResumeModalOpen(true)}
                  className="bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-sm gap-2 shadow-lg"
                >
                  <Unlock className="w-4 h-4" />
                  Resume Operations
                </Button>
              ) : (
                <Button
                  size="lg"
                  onClick={() => setIsKillModalOpen(true)}
                  className="bg-rose-600 hover:bg-rose-500 text-white font-bold text-sm gap-2 shadow-lg"
                >
                  <Power className="w-4 h-4" />
                  Activate Emergency Kill Switch
                </Button>
              )}
            </div>

            {/* Trip Telemetry Details if Tripped */}
            {safetyStatus.is_kill_switch_active && (
              <div className="p-3.5 rounded-lg bg-rose-950/40 border border-rose-500/50 text-xs text-rose-200 font-mono space-y-1.5">
                <div className="flex items-center justify-between">
                  <span>
                    Tripped At: <strong>{safetyStatus.last_tripped_at ? new Date(safetyStatus.last_tripped_at).toLocaleString() : '—'}</strong>
                  </span>
                  <span>
                    Tripped By: <strong>{safetyStatus.tripped_by || 'ADMIN'}</strong>
                  </span>
                </div>
                <div>
                  Reason: <em>"{safetyStatus.trip_reason || 'Manual emergency activation'}"</em>
                </div>
              </div>
            )}
          </Card>

          {/* Fine-Grained Safety Pause Toggles */}
          <Card className="p-4 bg-card/60 border-border/70 space-y-3">
            <h3 className="text-sm font-bold text-foreground border-b border-border/40 pb-2">
              Fine-Grained Safety Control Flags
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
              {/* Pause All Alerts */}
              <div className="p-3.5 rounded-lg bg-muted/15 border border-border/40 flex items-center justify-between">
                <div>
                  <span className="font-bold text-foreground block">Pause All Alerts</span>
                  <span className="text-muted-foreground text-[11px]">Suppress all incoming market notifications</span>
                </div>
                <Button
                  size="sm"
                  variant={safetyStatus.pause_all_alerts ? 'destructive' : 'outline'}
                  onClick={() => handleToggleSafetyFlag('pause_all_alerts')}
                  className="text-xs h-7"
                >
                  {safetyStatus.pause_all_alerts ? 'PAUSED' : 'ACTIVE'}
                </Button>
              </div>

              {/* Pause Opportunity Alerts */}
              <div className="p-3.5 rounded-lg bg-muted/15 border border-border/40 flex items-center justify-between">
                <div>
                  <span className="font-bold text-foreground block">Pause Opportunities</span>
                  <span className="text-muted-foreground text-[11px]">Halt multi-factor opportunity dispatch</span>
                </div>
                <Button
                  size="sm"
                  variant={safetyStatus.pause_opportunity_alerts ? 'destructive' : 'outline'}
                  onClick={() => handleToggleSafetyFlag('pause_opportunity_alerts')}
                  className="text-xs h-7"
                >
                  {safetyStatus.pause_opportunity_alerts ? 'PAUSED' : 'ACTIVE'}
                </Button>
              </div>

              {/* Pause Risk Assessment */}
              <div className="p-3.5 rounded-lg bg-muted/15 border border-border/40 flex items-center justify-between">
                <div>
                  <span className="font-bold text-foreground block">Pause Risk Assessment</span>
                  <span className="text-muted-foreground text-[11px]">Reject all trade proposal gates</span>
                </div>
                <Button
                  size="sm"
                  variant={safetyStatus.pause_risk_assessment ? 'destructive' : 'outline'}
                  onClick={() => handleToggleSafetyFlag('pause_risk_assessment')}
                  className="text-xs h-7"
                >
                  {safetyStatus.pause_risk_assessment ? 'PAUSED' : 'ACTIVE'}
                </Button>
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* =========================================================================
          CONFIRMATION MODAL: ACTIVATE KILL SWITCH
          ========================================================================= */}
      {isKillModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <Card className="max-w-md w-full p-5 bg-[#121824] border-rose-500/60 shadow-2xl space-y-4">
            <div className="flex items-center gap-2.5 text-rose-400">
              <ShieldAlert className="w-5 h-5" />
              <h3 className="text-base font-bold">Confirm Emergency Kill-Switch Activation</h3>
            </div>

            <p className="text-xs text-muted-foreground leading-relaxed">
              Activating the emergency kill switch will immediately halt all opportunity alerting, pause automated scanners, and block all trade evaluations.
            </p>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground block">
                Mandatory Detailed Reason (min 5 characters):
              </label>
              <textarea
                value={killReason}
                onChange={(e) => setKillReason(e.target.value)}
                placeholder="e.g. Extreme anomalous market volatility or unexpected news divergence"
                rows={3}
                className="w-full text-xs bg-muted/30 border border-border rounded p-2 text-foreground focus:outline-none focus:border-rose-500 font-sans"
              />
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-border/40">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsKillModalOpen(false)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={handleActivateKillSwitch}
                disabled={executingSafetyAction || killReason.trim().length < 5}
                className="text-xs bg-rose-600 hover:bg-rose-500 text-white font-bold"
              >
                {executingSafetyAction ? 'Activating...' : 'Confirm Emergency Shutdown'}
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* =========================================================================
          CONFIRMATION MODAL: RESUME OPERATIONS
          ========================================================================= */}
      {isResumeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <Card className="max-w-md w-full p-5 bg-[#121824] border-emerald-500/60 shadow-2xl space-y-4">
            <div className="flex items-center gap-2.5 text-emerald-400">
              <Unlock className="w-5 h-5" />
              <h3 className="text-base font-bold">Manual Operations Resume Validation</h3>
            </div>

            <p className="text-xs text-muted-foreground leading-relaxed">
              To restore normal operations, you must confirm that safety checks have passed and provide justification.
            </p>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground block">
                Type exact text: <span className="text-emerald-400 font-mono">I confirm safety checks passed</span>
              </label>
              <input
                type="text"
                value={resumeAcknowledgement}
                onChange={(e) => setResumeAcknowledgement(e.target.value)}
                placeholder="I confirm safety checks passed"
                className="w-full text-xs bg-muted/30 border border-border rounded p-2 text-foreground font-mono focus:outline-none focus:border-emerald-500"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-foreground block">Justification for Resuming:</label>
              <textarea
                value={resumeReason}
                onChange={(e) => setResumeReason(e.target.value)}
                placeholder="e.g. Market volatility subsided; data feeds verified stable."
                rows={2}
                className="w-full text-xs bg-muted/30 border border-border rounded p-2 text-foreground focus:outline-none focus:border-emerald-500 font-sans"
              />
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-border/40">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsResumeModalOpen(false)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={handleResumeOperations}
                disabled={
                  executingSafetyAction ||
                  resumeAcknowledgement.trim() !== 'I confirm safety checks passed' ||
                  resumeReason.trim().length < 5
                }
                className="text-xs bg-emerald-600 hover:bg-emerald-500 text-white font-bold"
              >
                {executingSafetyAction ? 'Resuming...' : 'Confirm & Restore Operations'}
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* =========================================================================
          MODAL: EDIT RISK PROFILE PARAMETERS
          ========================================================================= */}
      {isEditProfileOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
          <Card className="max-w-lg w-full p-5 bg-[#121824] border-border shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-border/40 pb-2.5">
              <h3 className="text-sm font-bold text-foreground">Edit Risk Profile Controls</h3>
              <button
                onClick={() => setIsEditProfileOpen(false)}
                className="text-muted-foreground hover:text-foreground text-xs font-bold"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="space-y-1">
                <label className="text-muted-foreground block font-semibold">Simulated Capital Base (₹)</label>
                <input
                  type="number"
                  value={editCapital}
                  onChange={(e) => setEditCapital(Number(e.target.value))}
                  step={100000}
                  className="w-full bg-muted/30 border border-border rounded p-2 text-foreground font-mono"
                />
              </div>

              <div className="space-y-1">
                <label className="text-muted-foreground block font-semibold">Risk Per Trade (%)</label>
                <input
                  type="number"
                  value={editRiskPerTrade}
                  onChange={(e) => setEditRiskPerTrade(Number(e.target.value))}
                  step={0.1}
                  min={0.1}
                  max={5.0}
                  className="w-full bg-muted/30 border border-border rounded p-2 text-foreground font-mono"
                />
              </div>

              <div className="space-y-1">
                <label className="text-muted-foreground block font-semibold">Max Daily Loss (%)</label>
                <input
                  type="number"
                  value={editMaxDailyLoss}
                  onChange={(e) => setEditMaxDailyLoss(Number(e.target.value))}
                  step={0.5}
                  min={0.5}
                  max={20.0}
                  className="w-full bg-muted/30 border border-border rounded p-2 text-foreground font-mono"
                />
              </div>

              <div className="space-y-1">
                <label className="text-muted-foreground block font-semibold">Max Open Positions</label>
                <input
                  type="number"
                  value={editMaxOpenPositions}
                  onChange={(e) => setEditMaxOpenPositions(Number(e.target.value))}
                  step={1}
                  min={1}
                  max={20}
                  className="w-full bg-muted/30 border border-border rounded p-2 text-foreground font-mono"
                />
              </div>
            </div>

            <div className="bg-amber-950/20 border border-amber-500/30 rounded p-2.5 text-[11px] text-amber-300">
              Note: Updating risk limits affects subsequent pre-trade risk assessments and daily loss budgets.
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-border/40">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setIsEditProfileOpen(false)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={handleSaveRiskProfile}
                disabled={savingProfile}
                className="text-xs bg-primary text-primary-foreground font-semibold"
              >
                {savingProfile ? 'Saving...' : 'Save Configuration'}
              </Button>
            </div>
          </Card>
        </div>
      )}

      {/* Telemetry Footer */}
      <div className="text-[11px] text-muted-foreground/80 flex flex-wrap items-center justify-between gap-2 border-t border-border/40 pt-3">
        <div className="flex items-center gap-3">
          <span>Alerts Engine (M15): <strong className="text-emerald-400">{alertStatus?.module_15_status || 'operational'}</strong></span>
          <span>Risk Engine (M16): <strong className="text-emerald-400">{riskStatus?.module_16_status || 'operational'}</strong></span>
          <span>Rules: <strong>{alertStatus?.total_rules_registered || 0} registered</strong></span>
        </div>
        <div className="flex items-center gap-2">
          <span>Active Profile: <strong>{riskStatus?.active_profile_name || 'DEFAULT_CONSERVATIVE'}</strong></span>
          <Badge variant="outline" className="text-[9px] py-0 px-1 border-muted-foreground/30">
            INDEPENDENT RISK GATES
          </Badge>
        </div>
      </div>
    </div>
  )
}
