import React from 'react'
import { Newspaper, Clock } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { cn, formatTimestamp } from '@/lib/utils'
import type { NewsSentimentSummary, NewsArticleItem } from '@/types/market'

interface NewsSentimentWidgetProps {
  sentimentData?: NewsSentimentSummary | null
  recentArticles?: NewsArticleItem[]
  isLoading?: boolean
}

export const NewsSentimentWidget: React.FC<NewsSentimentWidgetProps> = ({
  sentimentData,
  recentArticles = [],
  isLoading = false,
}) => {
  if (isLoading) {
    return (
      <Card className="border-slate-800 bg-[#121824] p-4">
        <div className="h-4 w-32 bg-slate-800 animate-pulse rounded mb-3" />
        <div className="h-32 w-full bg-slate-800/60 animate-pulse rounded" />
      </Card>
    )
  }

  const sentimentIndex = sentimentData?.market_sentiment_index ?? 0
  const verdict = sentimentData?.sentiment_verdict || 'NEUTRAL'
  const bullishPct = sentimentData?.bullish_pct ?? 25
  const bearishPct = sentimentData?.bearish_pct ?? 25
  const neutralPct = sentimentData?.neutral_pct ?? 50

  return (
    <Card className="border-slate-800 bg-[#121824] select-none">
      <CardHeader className="pb-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Newspaper className="h-4 w-4 text-blue-400" />
            <CardTitle className="text-xs uppercase tracking-wider font-mono">
              Market Intelligence & News Sentiment
            </CardTitle>
          </div>
          <Badge
            variant={
              verdict === 'BULLISH'
                ? 'success'
                : verdict === 'BEARISH'
                ? 'destructive'
                : 'neutral'
            }
            className="text-[10px] tracking-wider font-bold"
          >
            {verdict}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-4">
        {/* Sentiment Score & Distribution Bar */}
        <div className="space-y-1.5">
          <div className="flex justify-between items-baseline text-xs font-mono">
            <span className="text-slate-400">Market Sentiment Index:</span>
            <span
              className={cn(
                'text-base font-bold',
                sentimentIndex > 5
                  ? 'text-emerald-400'
                  : sentimentIndex < -5
                  ? 'text-rose-400'
                  : 'text-slate-300'
              )}
            >
              {sentimentIndex > 0 ? `+${sentimentIndex.toFixed(1)}` : sentimentIndex.toFixed(1)} / 100
            </span>
          </div>

          {/* Tri-Color Sentiment Ratio Bar */}
          <div className="h-2 w-full rounded bg-slate-900 overflow-hidden flex border border-slate-800">
            <div
              className="bg-emerald-500 transition-all"
              style={{ width: `${bullishPct}%` }}
              title={`Bullish: ${bullishPct.toFixed(1)}%`}
            />
            <div
              className="bg-slate-600 transition-all"
              style={{ width: `${neutralPct}%` }}
              title={`Neutral: ${neutralPct.toFixed(1)}%`}
            />
            <div
              className="bg-rose-500 transition-all"
              style={{ width: `${bearishPct}%` }}
              title={`Bearish: ${bearishPct.toFixed(1)}%`}
            />
          </div>

          <div className="flex justify-between text-[10px] font-mono text-slate-400 pt-0.5">
            <span className="text-emerald-400">Bullish: {bullishPct.toFixed(0)}%</span>
            <span className="text-slate-400">Neutral: {neutralPct.toFixed(0)}%</span>
            <span className="text-rose-400">Bearish: {bearishPct.toFixed(0)}%</span>
          </div>
        </div>

        {/* Recent Financial Headlines */}
        <div className="space-y-1.5">
          <span className="text-[10px] font-mono text-slate-400 uppercase tracking-wider block">
            Recent Financial Headlines ({sentimentData?.total_articles_analyzed || 0} Ingested)
          </span>
          <div className="space-y-1.5">
            {recentArticles.slice(0, 4).map((art) => (
              <div
                key={art.article_id || art.id}
                className="p-2 rounded bg-slate-900/60 border border-slate-850 hover:border-slate-750 transition-colors space-y-1 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <a
                    href={art.url || '#'}
                    target="_blank"
                    rel="noreferrer"
                    className="text-slate-200 hover:text-blue-400 font-medium line-clamp-1 flex-1 leading-snug"
                  >
                    {art.title}
                  </a>
                  <Badge
                    variant={
                      art.sentiment_label === 'BULLISH'
                        ? 'success'
                        : art.sentiment_label === 'BEARISH'
                        ? 'destructive'
                        : 'neutral'
                    }
                    className="text-[9px] py-0 px-1.5 shrink-0"
                  >
                    {art.sentiment_label}
                  </Badge>
                </div>

                <div className="flex items-center justify-between text-[10px] font-mono text-slate-500">
                  <span className="text-slate-400">{art.source_name}</span>
                  <span className="flex items-center gap-1">
                    <Clock className="h-2.5 w-2.5" />
                    {formatTimestamp(art.published_at)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Disclaimer */}
        <div className="rounded border border-slate-800 bg-slate-900/40 p-2 text-[10px] text-slate-500 font-mono">
          News sentiment reflects publisher polarity; it does not constitute investment advice or guarantee price trajectory.
        </div>
      </CardContent>
    </Card>
  )
}
