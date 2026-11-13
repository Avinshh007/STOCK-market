import React, { useState, useEffect, useCallback } from 'react'
import {
  Newspaper,
  RefreshCw,
  Search,
  ShieldAlert,
  AlertTriangle,
  Clock,
  ExternalLink,
  Calendar,
  Radio,
} from 'lucide-react'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import type {
  NewsArticleItem,
  NewsArticleListResponse,
  MarketSentimentSummaryResponse,
  EventListResponse,
  MarketEventItem,
  NewsSystemStatusResponse,
  SourceStatusDetail,
  NewsSyncResponse,
} from '@/types/news'

type ActiveTab = 'feed' | 'events' | 'sources'

export const MarketIntelligence: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ActiveTab>('feed')

  // Search and filter states
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [sentimentFilter, setSentimentFilter] = useState<string>('')
  const [impactFilter, setImpactFilter] = useState<string>('')
  const [tickerFilter, setTickerFilter] = useState<string>('')
  const [articlePage, setArticlePage] = useState<number>(1)

  // Data states
  const [articlesData, setArticlesData] = useState<NewsArticleListResponse | null>(null)
  const [sentimentSummary, setSentimentSummary] = useState<MarketSentimentSummaryResponse | null>(null)
  const [eventsData, setEventsData] = useState<EventListResponse | null>(null)
  const [systemStatus, setSystemStatus] = useState<NewsSystemStatusResponse | null>(null)

  // Operational states
  const [loading, setLoading] = useState<boolean>(true)
  const [syncing, setSyncing] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  // 1. Fetch News Articles
  const fetchArticles = useCallback(async (page: number, sentiment?: string, impact?: string, ticker?: string) => {
    try {
      const params: Record<string, string | number> = { page, page_size: 15 }
      if (sentiment) params.sentiment_label = sentiment
      if (impact) params.impact_rating = impact
      if (ticker) params.ticker = ticker
      const resp = await apiClient.get<NewsArticleListResponse>('/news/articles', { params })
      setArticlesData(resp.data)
    } catch (err) {
      console.error('Failed to load news articles:', err)
      setError('Unable to load news feed articles.')
    }
  }, [])

  // 2. Fetch Sentiment Summary Index
  const fetchSentimentSummary = useCallback(async () => {
    try {
      const resp = await apiClient.get<MarketSentimentSummaryResponse>('/news/sentiment/summary', {
        params: { time_window_hours: 24 },
      })
      setSentimentSummary(resp.data)
    } catch (err) {
      console.error('Failed to load sentiment summary:', err)
    }
  }, [])

  // 3. Fetch Market Events
  const fetchEvents = useCallback(async () => {
    try {
      const resp = await apiClient.get<EventListResponse>('/news/events', {
        params: { limit: 25 },
      })
      setEventsData(resp.data)
    } catch (err) {
      console.error('Failed to load market events:', err)
    }
  }, [])

  // 4. Fetch System & Sources Status
  const fetchSourcesStatus = useCallback(async () => {
    try {
      const resp = await apiClient.get<NewsSystemStatusResponse>('/news/status')
      setSystemStatus(resp.data)
    } catch (err) {
      console.error('Failed to load news system status:', err)
    }
  }, [])

  // Master Loader
  const loadAllData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      await Promise.all([
        fetchArticles(articlePage, sentimentFilter, impactFilter, tickerFilter),
        fetchSentimentSummary(),
        fetchEvents(),
        fetchSourcesStatus(),
      ])
    } catch (err: unknown) {
      console.error('Error loading news intelligence suite:', err)
      setError('Encountered an issue loading news intelligence.')
    } finally {
      setLoading(false)
    }
  }, [fetchArticles, fetchSentimentSummary, fetchEvents, fetchSourcesStatus, articlePage, sentimentFilter, impactFilter, tickerFilter])

  useEffect(() => {
    loadAllData()
  }, [loadAllData])

  // Trigger Feed Ingestion Sync
  const handleSyncNews = async () => {
    setSyncing(true)
    try {
      await apiClient.post<NewsSyncResponse>('/news/sync')
      await loadAllData()
    } catch (err) {
      console.error('Failed to trigger news sync:', err)
    } finally {
      setSyncing(false)
    }
  }

  // Toggle Source State
  const handleToggleSource = async (sourceId: number, currentState: boolean) => {
    try {
      await apiClient.post(`/news/sources/${sourceId}/toggle`, { is_enabled: !currentState })
      await fetchSourcesStatus()
    } catch (err) {
      console.error('Failed to toggle source:', err)
    }
  }

  // Filter articles by client search query if present
  const displayedArticles = (articlesData?.articles || []).filter(art => {
    if (!searchQuery.trim()) return true
    const q = searchQuery.toLowerCase()
    return (
      art.title.toLowerCase().includes(q) ||
      (art.summary && art.summary.toLowerCase().includes(q)) ||
      art.source_name.toLowerCase().includes(q) ||
      (art.primary_entity && art.primary_entity.toLowerCase().includes(q))
    )
  })

  return (
    <div className="space-y-6 max-w-[1720px] mx-auto pb-12">
      {/* 1. Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-cyan-400 uppercase tracking-wider mb-1">
            <Newspaper className="w-3.5 h-3.5" />
            <span>Module 08 & 09 / News Intelligence & Sentiment Analysis</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-100 flex items-center space-x-3">
            <span>Market News Intelligence & Sentiment Engine</span>
          </h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Real-time financial news ingestion across 20 publishers, NLP sentiment scoring (-100 to +100), and macro event detection
          </p>
        </div>

        {/* Provenance & Action Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-300 text-xs font-mono">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 mr-1.5 animate-pulse" />
            REAL & SIMULATED INTELLIGENCE
          </span>
          <span className="inline-flex items-center px-2.5 py-1 rounded bg-slate-800/80 border border-slate-700 text-slate-300 text-xs font-mono">
            BROKER: SIMULATED_NO_BROKER
          </span>
          <Button
            variant="primary"
            size="sm"
            onClick={handleSyncNews}
            disabled={syncing || loading}
            className="text-xs h-8"
          >
            <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${syncing ? 'animate-spin' : ''}`} />
            Ingest News Feeds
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

      {/* 2. Hero Sentiment Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {/* Market Sentiment Index */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Market Sentiment Index</div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className={`text-2xl font-bold font-mono ${
              (sentimentSummary?.market_sentiment_index ?? 0) > 10
                ? 'text-emerald-400'
                : (sentimentSummary?.market_sentiment_index ?? 0) < -10
                ? 'text-rose-400'
                : 'text-amber-400'
            }`}>
              {(sentimentSummary?.market_sentiment_index ?? 0) > 0 ? '+' : ''}{sentimentSummary?.market_sentiment_index?.toFixed(1) ?? '0.0'}
            </span>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-800 text-slate-300 font-semibold">
              {sentimentSummary?.sentiment_verdict || 'NEUTRAL'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">Scale: -100 to +100</div>
        </Card>

        {/* Sentiment Distribution Ratio */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Sentiment Ratio</div>
          <div className="flex items-center space-x-1.5 mt-2">
            <span className="text-xs font-mono font-bold text-emerald-400">{sentimentSummary?.bullish_pct?.toFixed(0) ?? '0'}%</span>
            <span className="text-slate-600">/</span>
            <span className="text-xs font-mono font-bold text-slate-400">{sentimentSummary?.neutral_pct?.toFixed(0) ?? '0'}%</span>
            <span className="text-slate-600">/</span>
            <span className="text-xs font-mono font-bold text-rose-400">{sentimentSummary?.bearish_pct?.toFixed(0) ?? '0'}%</span>
          </div>
          <div className="w-full bg-slate-900 h-1.5 rounded-full overflow-hidden flex mt-2">
            <div className="bg-emerald-500 h-full" style={{ width: `${sentimentSummary?.bullish_pct ?? 33}%` }} />
            <div className="bg-slate-600 h-full" style={{ width: `${sentimentSummary?.neutral_pct ?? 34}%` }} />
            <div className="bg-rose-500 h-full" style={{ width: `${sentimentSummary?.bearish_pct ?? 33}%` }} />
          </div>
        </Card>

        {/* Articles Ingested */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Articles Analyzed</div>
          <div className="text-2xl font-bold font-mono text-cyan-400 mt-1">
            {sentimentSummary?.total_articles_analyzed ?? 0}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">Past 24 Hours Window</div>
        </Card>

        {/* High Impact Breaking News */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">High Impact News</div>
          <div className="text-2xl font-bold font-mono text-amber-400 mt-1">
            {sentimentSummary?.high_impact_news_count ?? 0}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">Material Market Events</div>
        </Card>

        {/* Top Bullish Entity */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Top Bullish Ticker</div>
          <div className="text-lg font-bold font-mono text-emerald-400 mt-1 truncate">
            {sentimentSummary?.top_bullish_tickers?.[0]?.ticker || 'NIFTY'}
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            Score: +{sentimentSummary?.top_bullish_tickers?.[0]?.avg_sentiment_score?.toFixed(2) ?? '0.65'}
          </div>
        </Card>

        {/* Active Sources Health */}
        <Card className="bg-[#0E131F] border-slate-800 p-3.5">
          <div className="text-[11px] font-mono uppercase text-slate-400">Sources Health</div>
          <div className="flex items-center space-x-1.5 mt-1">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            <span className="text-base font-bold font-mono text-slate-200">
              {systemStatus?.operational_sources_count ?? 4} / {systemStatus?.total_sources ?? 20}
            </span>
          </div>
          <div className="text-[10px] text-slate-500 font-mono mt-0.5">
            {systemStatus?.pending_license_count ?? 16} Registry/Pending
          </div>
        </Card>
      </div>

      {/* 3. Tab Navigation Strip */}
      <div className="flex border-b border-slate-800 space-x-6 text-sm font-medium">
        <button
          onClick={() => setActiveTab('feed')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'feed'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Newspaper className="w-4 h-4" />
          <span>Live Financial News Feed</span>
        </button>

        <button
          onClick={() => setActiveTab('events')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'events'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Calendar className="w-4 h-4" />
          <span>Macro & Corporate Events</span>
        </button>

        <button
          onClick={() => setActiveTab('sources')}
          className={`pb-3 px-1 border-b-2 transition-all flex items-center space-x-2 ${
            activeTab === 'sources'
              ? 'border-blue-500 text-white font-semibold'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <Radio className="w-4 h-4" />
          <span>Source Registry & Audit ({systemStatus?.total_sources ?? 20})</span>
        </button>
      </div>

      {/* 4. TAB 1: Live Financial News Feed */}
      {activeTab === 'feed' && (
        <div className="space-y-4">
          {/* Search & Filter Strip */}
          <div className="bg-[#0E131F] border border-slate-800 rounded-lg p-3.5 flex flex-wrap items-center justify-between gap-3 shadow-sm text-xs font-mono">
            {/* Search Input */}
            <div className="flex-1 min-w-[240px] flex items-center bg-slate-900 border border-slate-800 rounded px-3 py-1.5">
              <Search className="w-3.5 h-3.5 text-slate-500 mr-2 shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search headlines, tickers, or publishers..."
                className="bg-transparent text-slate-200 text-xs outline-none w-full placeholder:text-slate-600"
              />
            </div>

            {/* Filter Dropdowns */}
            <div className="flex flex-wrap items-center gap-2">
              {/* Sentiment Dropdown */}
              <select
                value={sentimentFilter}
                onChange={(e) => {
                  setSentimentFilter(e.target.value)
                  setArticlePage(1)
                }}
                className="bg-slate-900 border border-slate-800 text-slate-300 rounded px-2.5 py-1.5 text-xs outline-none"
              >
                <option value="">All Sentiments</option>
                <option value="BULLISH">Bullish Only</option>
                <option value="BEARISH">Bearish Only</option>
                <option value="NEUTRAL">Neutral Only</option>
              </select>

              {/* Impact Dropdown */}
              <select
                value={impactFilter}
                onChange={(e) => {
                  setImpactFilter(e.target.value)
                  setArticlePage(1)
                }}
                className="bg-slate-900 border border-slate-800 text-slate-300 rounded px-2.5 py-1.5 text-xs outline-none"
              >
                <option value="">All Impact Ratings</option>
                <option value="HIGH">High Impact</option>
                <option value="MEDIUM">Medium Impact</option>
                <option value="LOW">Low Impact</option>
              </select>

              {/* Ticker Input */}
              <input
                type="text"
                value={tickerFilter}
                onChange={(e) => {
                  setTickerFilter(e.target.value)
                  setArticlePage(1)
                }}
                placeholder="Ticker (e.g. NIFTY)"
                className="bg-slate-900 border border-slate-800 text-slate-300 rounded px-2.5 py-1.5 text-xs outline-none w-28 uppercase"
              />
            </div>
          </div>

          {/* Articles Stream */}
          <div className="space-y-3">
            {displayedArticles.map((article: NewsArticleItem) => {
              const isBull = article.sentiment_label === 'BULLISH'
              const isBear = article.sentiment_label === 'BEARISH'
              const isHighImpact = article.impact_rating === 'HIGH'

              return (
                <Card key={article.id} className="bg-[#0E131F] border-slate-800 p-4 hover:border-slate-700 transition-colors">
                  <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
                    <div className="space-y-1.5 flex-1">
                      {/* Meta Pills */}
                      <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
                        <span className="font-semibold text-cyan-400 bg-cyan-950/30 px-2 py-0.5 rounded border border-cyan-800/40">
                          {article.source_name}
                        </span>
                        <span className="text-slate-500">•</span>
                        <span className="text-slate-400 flex items-center">
                          <Clock className="w-3 h-3 mr-1" />
                          {new Date(article.published_at).toLocaleString('en-IN', {
                            dateStyle: 'short',
                            timeStyle: 'short',
                            timeZone: 'Asia/Kolkata',
                          })}
                        </span>
                        {article.primary_entity && (
                          <span className="px-1.5 py-0.2 rounded bg-slate-800 text-slate-300 font-bold">
                            {article.primary_entity}
                          </span>
                        )}
                        <span className="px-1.5 py-0.2 rounded bg-slate-900 text-slate-500 border border-slate-800 text-[10px]">
                          {article.impact_horizon?.replace(/_/g, ' ') || 'INTRADAY'}
                        </span>
                      </div>

                      {/* Headline */}
                      <h3 className="text-sm font-semibold text-white leading-snug hover:text-blue-400 transition-colors">
                        {article.url ? (
                          <a href={article.url} target="_blank" rel="noopener noreferrer" className="flex items-center space-x-1">
                            <span>{article.title}</span>
                            <ExternalLink className="w-3 h-3 ml-1 shrink-0 opacity-60" />
                          </a>
                        ) : (
                          article.title
                        )}
                      </h3>

                      {/* Summary */}
                      {article.summary && (
                        <p className="text-xs text-slate-400 line-clamp-2 leading-relaxed font-sans">
                          {article.summary}
                        </p>
                      )}
                    </div>

                    {/* Sentiment & Impact Badges */}
                    <div className="flex md:flex-col items-center md:items-end gap-2 shrink-0 font-mono text-xs">
                      {/* Sentiment Badge */}
                      <span className={`px-2.5 py-1 rounded text-xs font-bold border ${
                        isBull
                          ? 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                          : isBear
                          ? 'bg-rose-500/20 text-rose-400 border-rose-500/30'
                          : 'bg-slate-800 text-slate-300 border-slate-700'
                      }`}>
                        {article.sentiment_label} ({article.sentiment_score > 0 ? '+' : ''}{article.sentiment_score.toFixed(2)})
                      </span>

                      {/* Impact Pill */}
                      <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                        isHighImpact
                          ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                          : 'bg-slate-900 text-slate-400 border border-slate-800'
                      }`}>
                        {article.impact_rating} IMPACT
                      </span>
                    </div>
                  </div>
                </Card>
              )
            })}

            {displayedArticles.length === 0 && (
              <div className="py-12 text-center text-slate-500 font-mono text-xs">
                No news articles match the selected search criteria.
              </div>
            )}
          </div>

          {/* Pagination Bar */}
          {articlesData && articlesData.total_articles > 15 && (
            <div className="flex items-center justify-between pt-3 border-t border-slate-800 text-xs font-mono text-slate-400">
              <span>Page {articlesData.page} of {Math.ceil(articlesData.total_articles / articlesData.page_size)} ({articlesData.total_articles} Total Articles)</span>
              <div className="space-x-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={articlesData.page <= 1}
                  onClick={() => setArticlePage(prev => Math.max(1, prev - 1))}
                  className="text-xs h-7"
                >
                  Previous
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={articlesData.page >= Math.ceil(articlesData.total_articles / articlesData.page_size)}
                  onClick={() => setArticlePage(prev => prev + 1)}
                  className="text-xs h-7"
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 5. TAB 2: Corporate & Macro Events */}
      {activeTab === 'events' && (
        <Card className="bg-[#0E131F] border-slate-800 p-5">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
            <div className="flex items-center space-x-2">
              <Calendar className="w-4 h-4 text-purple-400" />
              <h2 className="text-sm font-semibold text-slate-100">
                High-Conviction Financial & Macroeconomic Events ({eventsData?.total_events ?? 0})
              </h2>
            </div>
            <span className="text-xs font-mono text-slate-400">
              Cross-Publisher Clustered Impact
            </span>
          </div>

          <div className="space-y-3 font-mono text-xs">
            {eventsData?.events?.map((evt: MarketEventItem) => (
              <div key={evt.id} className="bg-slate-900/70 border border-slate-800 rounded-lg p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center space-x-2">
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/30">
                      {evt.event_type}
                    </span>
                    <span className="text-slate-500">•</span>
                    <span className="text-slate-400">
                      {new Date(evt.event_timestamp).toLocaleDateString('en-IN', {
                        day: '2-digit',
                        month: 'short',
                        year: 'numeric',
                      })}
                    </span>
                    {evt.affected_tickers && (
                      <span className="px-1.5 py-0.2 rounded bg-slate-800 text-slate-200 font-bold">
                        {evt.affected_tickers}
                      </span>
                    )}
                  </div>

                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                    evt.sentiment === 'BULLISH'
                      ? 'bg-emerald-500/20 text-emerald-400'
                      : evt.sentiment === 'BEARISH'
                      ? 'bg-rose-500/20 text-rose-400'
                      : 'bg-slate-800 text-slate-300'
                  }`}>
                    {evt.sentiment} ({evt.impact_level} IMPACT)
                  </span>
                </div>

                <div className="text-sm font-semibold text-white font-sans">
                  {evt.headline}
                </div>

                {evt.description && (
                  <p className="text-slate-400 text-xs font-sans leading-relaxed">
                    {evt.description}
                  </p>
                )}
              </div>
            ))}

            {(!eventsData?.events || eventsData.events.length === 0) && (
              <div className="py-8 text-center text-slate-500">
                No high-conviction events detected in recent window.
              </div>
            )}
          </div>
        </Card>
      )}

      {/* 6. TAB 3: Source Registry & Health */}
      {activeTab === 'sources' && (
        <Card className="bg-[#0E131F] border-slate-800 p-5">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3 mb-4">
            <div className="flex items-center space-x-2">
              <Radio className="w-4 h-4 text-cyan-400" />
              <h2 className="text-sm font-semibold text-slate-100">
                Intelligence Source Registry & Licensure Audit
              </h2>
            </div>
            <span className="text-xs font-mono text-slate-400">
              20 Registered Publishers & Feeds
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 text-[11px] uppercase">
                  <th className="py-2.5 px-3 text-left">Publisher Source</th>
                  <th className="py-2.5 px-3 text-left">Category</th>
                  <th className="py-2.5 px-3 text-center">Status</th>
                  <th className="py-2.5 px-3 text-center">Health</th>
                  <th className="py-2.5 px-3 text-right">Articles Collected</th>
                  <th className="py-2.5 px-3 text-center">Access Control</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-300">
                {systemStatus?.sources?.map((src: SourceStatusDetail) => {
                  const isOp = src.operational_classification === 'OPERATIONAL'
                  return (
                    <tr key={src.id} className="hover:bg-slate-900/50 transition-colors">
                      <td className="py-2.5 px-3 font-semibold text-white">{src.source_name}</td>
                      <td className="py-2.5 px-3 text-slate-400">{src.category}</td>
                      <td className="py-2.5 px-3 text-center">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          isOp
                            ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                            : 'bg-purple-500/20 text-purple-300 border border-purple-500/30'
                        }`}>
                          {src.operational_classification}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <span className={`px-1.5 py-0.5 rounded text-[10px] ${
                          src.health_status === 'HEALTHY'
                            ? 'text-emerald-400'
                            : 'text-slate-400'
                        }`}>
                          {src.health_status}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-200 font-bold">
                        {src.articles_collected.toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        <Button
                          size="sm"
                          variant={src.is_enabled ? 'outline' : 'ghost'}
                          onClick={() => handleToggleSource(src.id, src.is_enabled)}
                          className="text-[10px] h-6 px-2"
                        >
                          {src.is_enabled ? 'Enabled' : 'Disabled'}
                        </Button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* 7. Regulatory Disclaimer */}
      <div className="bg-amber-950/20 border border-amber-900/40 rounded-lg p-3.5 flex items-start space-x-3 text-xs text-amber-300/90 font-mono">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <strong className="text-amber-300 font-semibold">DISCLAIMER:</strong> News sentiment and entity recognition reflect natural language processing models executed on ingested feeds. They represent qualitative heuristics rather than investment advice or verified market facts. Broker integration is inactive (`SIMULATED_NO_BROKER`).
        </div>
      </div>
    </div>
  )
}
