/**
 * Type definitions for News Intelligence, Sentiment Analysis, and Market Events.
 * Matches backend schemas in backend/app/schemas/news.py
 */

export interface NewsArticleItem {
  id: number
  article_id: string
  title: string
  source_name: string
  source_category: string
  url?: string | null
  published_at: string
  summary?: string | null
  content?: string | null
  author?: string | null
  sentiment_score: number
  sentiment_label: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | string
  confidence: number
  impact_rating: 'HIGH' | 'MEDIUM' | 'LOW' | string
  sentiment_reasoning?: string | null
  is_mixed_sentiment: boolean
  primary_entity?: string | null
  tagged_entities?: string | null
  event_category?: string | null
  importance_score: number
  impact_horizon: string
  impact_explanation?: string | null
  event_group_id?: string | null
  event_group_title?: string | null
  is_simulated: boolean
  created_at: string
}

export interface NewsArticleListResponse {
  total_articles: number
  page: number
  page_size: number
  articles: NewsArticleItem[]
  is_simulated: boolean
  label: string
  timestamp: string
}

export interface TickerSentimentItem {
  ticker: string
  mention_count: number
  avg_sentiment_score: number
  sentiment_label: string
  bullish_articles: number
  bearish_articles: number
  neutral_articles: number
}

export interface CategorySentimentItem {
  category: string
  article_count: number
  avg_sentiment_score: number
  bullish_pct: number
  bearish_pct: number
  neutral_pct: number
}

export interface MarketSentimentSummaryResponse {
  time_window_hours: number
  total_articles_analyzed: number
  market_sentiment_index: number
  sentiment_verdict: 'BULLISH' | 'BEARISH' | 'NEUTRAL' | string
  bullish_pct: number
  bearish_pct: number
  neutral_pct: number
  high_impact_news_count: number
  top_bullish_tickers: TickerSentimentItem[]
  top_bearish_tickers: TickerSentimentItem[]
  category_breakdown: CategorySentimentItem[]
  recent_events_count: number
  ai_summary?: string | null
  is_simulated: boolean
  label: string
  timestamp: string
}

export interface MarketEventItem {
  id: number
  event_id: string
  event_type: string
  event_nature: string
  headline: string
  description?: string | null
  impact_level: string
  sentiment: string
  affected_tickers?: string | null
  event_timestamp: string
  source?: string | null
  importance_score: number
  impact_horizon: string
  confidence: number
  explanation?: string | null
  is_simulated: boolean
  created_at: string
}

export interface EventListResponse {
  total_events: number
  events: MarketEventItem[]
  timestamp: string
}

export interface SourceStatusDetail {
  id: number
  source_name: string
  category: string
  access_method: string
  endpoint_url?: string | null
  is_enabled: boolean
  operational_classification: string
  health_status: string
  http_status?: number | null
  auth_required: boolean
  auth_type: string
  license_notes?: string | null
  sync_interval_minutes: number
  last_successful_sync?: string | null
  last_error?: string | null
  articles_collected: number
  connectivity_verified: boolean
}

export interface NewsSystemStatusResponse {
  module_number: number
  module_name: string
  system_status: string
  total_sources: number
  operational_sources_count: number
  pending_license_count: number
  auth_required_count: number
  temporarily_unavailable_count: number
  registry_only_count: number
  sources: SourceStatusDetail[]
  timestamp: string
}

export interface NewsSyncResponse {
  status: string
  sources_synced: number
  new_articles_ingested: number
  total_articles_in_db: number
  errors: string[]
  timestamp: string
}
