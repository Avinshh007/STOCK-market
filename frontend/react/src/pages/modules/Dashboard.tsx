import React, { useState, useEffect, useCallback } from 'react'
import {
  RefreshCw,
  Radio,
  Clock,
  Play,
  Square,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { useMarketSocket } from '@/hooks/useMarketSocket'
import { useAuthStore } from '@/stores/authStore'
import { Button } from '@/components/ui/Button'
import { Badge } from '@/components/ui/Badge'
import { StatusIndicator } from '@/components/ui/StatusIndicator'
import { QuoteCard } from '@/components/dashboard/QuoteCard'
import { MarketBiasWidget } from '@/components/dashboard/MarketBiasWidget'
import { GlobalCuesWidget } from '@/components/dashboard/GlobalCuesWidget'
import { NewsSentimentWidget } from '@/components/dashboard/NewsSentimentWidget'
import { OpportunityAlertsWidget } from '@/components/dashboard/OpportunityAlertsWidget'
import { PaperPortfolioWidget } from '@/components/dashboard/PaperPortfolioWidget'
import { SystemMonitorWidget } from '@/components/dashboard/SystemMonitorWidget'
import type {
  MarketQuote,
  MarketBiasData,
  GlobalMarketSummary,
  InstitutionalFlows,
  NewsSentimentSummary,
  NewsArticleItem,
  AlertEventItem,
  PaperPositionItem,
  RiskLimitUsage,
  SystemMonitoringDashboard,
} from '@/types/market'

export const Dashboard: React.FC = () => {
  const { hasRole } = useAuthStore()
  const { status: wsStatus, quotes: wsQuotes, isFeedStale } = useMarketSocket()

  // State
  const [initialQuotes, setInitialQuotes] = useState<Record<string, MarketQuote>>({})
  const [biasData, setBiasData] = useState<MarketBiasData | null>(null)
  const [globalData, setGlobalData] = useState<GlobalMarketSummary | null>(null)
  const [flowsData, setFlowsData] = useState<InstitutionalFlows | null>(null)
  const [sentimentData, setSentimentData] = useState<NewsSentimentSummary | null>(null)
  const [recentArticles, setRecentArticles] = useState<NewsArticleItem[]>([])
  const [alerts, setAlerts] = useState<AlertEventItem[]>([])
  const [positions, setPositions] = useState<PaperPositionItem[]>([])
  const [riskLimits, setRiskLimits] = useState<RiskLimitUsage | null>(null)
  const [monitoringData, setMonitoringData] = useState<SystemMonitoringDashboard | null>(null)

  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false)
  const [lastRefreshed, setLastRefreshed] = useState<Date>(new Date())
  const [feedRunning, setFeedRunning] = useState<boolean>(false)

  // Fetch all dashboard data concurrently
  const fetchDashboardData = useCallback(async () => {
    try {
      const [
        quotesRes,
        biasRes,
        globalRes,
        flowsRes,
        sentimentRes,
        articlesRes,
        alertsRes,
        positionsRes,
        riskRes,
        monRes,
        mktStatusRes,
      ] = await Promise.allSettled([
        apiClient.get<MarketQuote[]>('/market/latest'),
        apiClient.get<MarketBiasData>('/bias/latest?symbol=NIFTY+50'),
        apiClient.get<GlobalMarketSummary>('/global/summary'),
        apiClient.get<InstitutionalFlows>('/flows/summary'),
        apiClient.get<NewsSentimentSummary>('/news/sentiment/summary'),
        apiClient.get<{ articles: NewsArticleItem[] }>('/news/articles?page=1&page_size=4'),
        apiClient.get<AlertEventItem[]>('/alerts/latest?limit=5'),
        apiClient.get<PaperPositionItem[]>('/paper-trading/positions'),
        apiClient.get<RiskLimitUsage>('/risk/limits'),
        apiClient.get<SystemMonitoringDashboard>('/operations/monitoring-dashboard'),
        apiClient.get<{ is_simulating?: boolean; is_running?: boolean }>('/market/status'),
      ])

      // 1. Quotes
      if (quotesRes.status === 'fulfilled') {
        const qMap: Record<string, MarketQuote> = {}
        for (const q of quotesRes.value.data) {
          qMap[q.tradingsymbol] = q
          qMap[q.instrument_key] = q
        }
        setInitialQuotes(qMap)
      }

      // 2. Bias
      if (biasRes.status === 'fulfilled') {
        setBiasData(biasRes.value.data)
      }

      // 3. Global
      if (globalRes.status === 'fulfilled') {
        setGlobalData(globalRes.value.data)
      }

      // 4. Flows
      if (flowsRes.status === 'fulfilled') {
        setFlowsData(flowsRes.value.data)
      }

      // 5. News Sentiment
      if (sentimentRes.status === 'fulfilled') {
        setSentimentData(sentimentRes.value.data)
      }

      // 6. Recent Articles
      if (articlesRes.status === 'fulfilled') {
        setRecentArticles(articlesRes.value.data.articles || [])
      }

      // 7. Alerts
      if (alertsRes.status === 'fulfilled') {
        setAlerts(alertsRes.value.data || [])
      }

      // 8. Positions
      if (positionsRes.status === 'fulfilled') {
        setPositions(positionsRes.value.data || [])
      }

      // 9. Risk Limits
      if (riskRes.status === 'fulfilled') {
        setRiskLimits(riskRes.value.data)
      }

      // 10. Monitoring
      if (monRes.status === 'fulfilled') {
        setMonitoringData(monRes.value.data)
      }

      // 11. Market feed status
      if (mktStatusRes.status === 'fulfilled') {
        setFeedRunning(Boolean(mktStatusRes.value.data.is_simulating ?? mktStatusRes.value.data.is_running))
      }

      setLastRefreshed(new Date())
    } finally {
      setIsLoading(false)
      setIsRefreshing(false)
    }
  }, [])

  // Initial load and 15s controlled polling interval
  useEffect(() => {
    fetchDashboardData()
    const timer = setInterval(() => {
      fetchDashboardData()
    }, 15000)
    return () => clearInterval(timer)
  }, [fetchDashboardData])

  const handleManualRefresh = () => {
    setIsRefreshing(true)
    fetchDashboardData()
  }

  // Toggle live feed simulation (Operators/Admin only)
  const toggleFeed = async () => {
    try {
      if (feedRunning) {
        await apiClient.post('/market/simulation/stop')
        setFeedRunning(false)
      } else {
        await apiClient.post('/market/simulation/start')
        setFeedRunning(true)
      }
    } catch {
      // Ignore
    }
  }

  // Merge WebSocket ticks with baseline REST quotes
  const activeQuotes = { ...initialQuotes, ...wsQuotes }
  const niftyQuote = activeQuotes['NIFTY'] || activeQuotes['NSE_INDEX|Nifty 50']
  const bankNiftyQuote = activeQuotes['BANKNIFTY'] || activeQuotes['NSE_INDEX|Nifty Bank']
  const relianceQuote = activeQuotes['RELIANCE']
  const tcsQuote = activeQuotes['TCS']

  return (
    <div className="space-y-5 max-w-7xl mx-auto select-none">
      {/* Top Header Bar: Title, WebSocket Status, Refresh Button */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-slate-800 pb-3">
        <div>
          <div className="flex items-center gap-2 mb-0.5">
            <span className="text-[11px] font-mono text-blue-400 uppercase tracking-widest font-bold">
              Trading Terminal Overview
            </span>
            <span className="text-slate-600">•</span>
            <Badge variant="simulated">
              SIMULATED TEST DATA
            </Badge>
          </div>
          <h1 className="text-xl font-bold uppercase tracking-wider text-slate-100">
            Market Intelligence Command Center
          </h1>
        </div>

        <div className="flex items-center gap-2.5">
          {/* WebSocket Feed Indicator */}
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#121824] border border-slate-800 text-xs font-mono">
            <Radio className="h-3.5 w-3.5 text-blue-400" />
            <span className="text-slate-400">WS:</span>
            <StatusIndicator
              status={
                wsStatus === 'CONNECTED'
                  ? isFeedStale
                    ? 'STALE'
                    : 'LIVE'
                  : wsStatus === 'CONNECTING' || wsStatus === 'RECONNECTING'
                  ? 'CHECKING'
                  : 'DISCONNECTED'
              }
              label={wsStatus === 'CONNECTED' ? (isFeedStale ? 'STALE' : 'STREAMING') : wsStatus}
            />
          </div>

          {/* Simulation Start / Stop Button for OPERATOR/ADMIN */}
          {hasRole(['ADMIN', 'OPERATOR']) && (
            <Button
              variant={feedRunning ? 'destructive' : 'terminal'}
              size="sm"
              leftIcon={feedRunning ? <Square className="h-3 w-3" /> : <Play className="h-3 w-3" />}
              onClick={toggleFeed}
              title={feedRunning ? 'Pause Synthetic Tick Stream' : 'Start Synthetic Tick Stream'}
            >
              {feedRunning ? 'Stop Feed' : 'Start Feed'}
            </Button>
          )}

          {/* Refresh Button */}
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<RefreshCw className={`h-3 w-3 ${isRefreshing ? 'animate-spin' : ''}`} />}
            onClick={handleManualRefresh}
            disabled={isRefreshing}
            title="Refresh All Dashboard Telemetry"
          >
            Refresh
          </Button>

          <span className="text-[10px] font-mono text-slate-500 hidden md:inline-flex items-center gap-1">
            <Clock className="h-2.5 w-2.5" />
            {lastRefreshed.toLocaleTimeString()}
          </span>
        </div>
      </div>

      {/* Row 1: Primary Market Quote Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <QuoteCard
          title="NIFTY 50"
          symbol="NIFTY"
          quote={niftyQuote}
          isStale={isFeedStale}
        />
        <QuoteCard
          title="BANK NIFTY"
          symbol="BANKNIFTY"
          quote={bankNiftyQuote}
          isStale={isFeedStale}
        />
        <QuoteCard
          title="RELIANCE IND."
          symbol="RELIANCE"
          quote={relianceQuote}
          isStale={isFeedStale}
        />
        <QuoteCard
          title="TCS LTD."
          symbol="TCS"
          quote={tcsQuote}
          isStale={isFeedStale}
        />
      </div>

      {/* Row 2: Market Bias & Global Cues */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <MarketBiasWidget
          biasData={biasData}
          isLoading={isLoading}
        />
        <GlobalCuesWidget
          globalData={globalData}
          flowsData={flowsData}
          isLoading={isLoading}
        />
      </div>

      {/* Row 3: News Sentiment & Opportunity Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <NewsSentimentWidget
          sentimentData={sentimentData}
          recentArticles={recentArticles}
          isLoading={isLoading}
        />
        <OpportunityAlertsWidget
          alerts={alerts}
          isLoading={isLoading}
        />
      </div>

      {/* Row 4: Paper Portfolio Summary & System Observability */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <PaperPortfolioWidget
          positions={positions}
          riskLimits={riskLimits}
          isLoading={isLoading}
        />
        <SystemMonitorWidget
          dashboardData={monitoringData}
          isLoading={isLoading}
        />
      </div>
    </div>
  )
}
