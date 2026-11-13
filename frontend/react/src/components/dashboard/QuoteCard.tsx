import React, { useEffect, useRef, useState } from 'react'
import { TrendingUp, TrendingDown, Clock, AlertTriangle } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { formatCurrency, formatPercent, cn } from '@/lib/utils'
import type { MarketQuote } from '@/types/market'

interface QuoteCardProps {
  quote?: MarketQuote
  title?: string
  symbol: string
  isStale?: boolean
  className?: string
}

export const QuoteCard: React.FC<QuoteCardProps> = ({
  quote,
  title,
  symbol,
  isStale = false,
  className,
}) => {
  const [flash, setFlash] = useState<'up' | 'down' | null>(null)
  const prevPriceRef = useRef<number | undefined>(quote?.last_price)

  useEffect(() => {
    if (quote?.last_price !== undefined && prevPriceRef.current !== undefined) {
      if (quote.last_price > prevPriceRef.current) {
        setFlash('up')
      } else if (quote.last_price < prevPriceRef.current) {
        setFlash('down')
      }
      const timer = setTimeout(() => setFlash(null), 800)
      prevPriceRef.current = quote.last_price
      return () => clearTimeout(timer)
    }
    prevPriceRef.current = quote?.last_price
  }, [quote?.last_price])

  if (!quote) {
    return (
      <Card className={cn('p-4 space-y-2 border-slate-800 bg-[#121824]', className)}>
        <div className="flex justify-between items-center">
          <span className="text-xs font-bold text-slate-300 font-mono">{symbol}</span>
          <Badge variant="neutral">LOADING...</Badge>
        </div>
        <div className="h-8 w-24 bg-slate-800/80 animate-pulse rounded" />
      </Card>
    )
  }

  const isPositive = quote.change >= 0
  const displayName = title || quote.tradingsymbol || symbol

  return (
    <Card
      className={cn(
        'border-slate-800 bg-[#121824] transition-colors relative overflow-hidden select-none',
        flash === 'up' && 'border-emerald-500/50 bg-emerald-950/20',
        flash === 'down' && 'border-rose-500/50 bg-rose-950/20',
        className
      )}
    >
      <CardContent className="p-4 space-y-3">
        {/* Top Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold tracking-wider text-slate-100 uppercase font-mono">
              {displayName}
            </span>
            <Badge variant="simulated" className="text-[9px] py-0 px-1.5">
              SIMULATED
            </Badge>
          </div>
          {isStale && (
            <Badge variant="warning" className="text-[9px] py-0 px-1.5 flex items-center gap-1">
              <AlertTriangle className="h-2.5 w-2.5" />
              STALE
            </Badge>
          )}
        </div>

        {/* LTP and Change Indicator */}
        <div className="flex items-baseline justify-between gap-3">
          <span className="text-2xl font-bold tracking-tight text-slate-100 font-mono">
            {formatCurrency(quote.last_price)}
          </span>

          <div
            className={cn(
              'flex items-center gap-1 px-2 py-0.5 rounded text-xs font-bold font-mono tracking-wide',
              isPositive
                ? 'bg-emerald-950/70 text-emerald-400 border border-emerald-800/50'
                : 'bg-rose-950/70 text-rose-400 border border-rose-800/50'
            )}
          >
            {isPositive ? (
              <TrendingUp className="h-3.5 w-3.5 shrink-0" />
            ) : (
              <TrendingDown className="h-3.5 w-3.5 shrink-0" />
            )}
            <span>{isPositive ? `+${quote.change.toFixed(2)}` : quote.change.toFixed(2)}</span>
            <span className="text-[10px] opacity-80">({formatPercent(quote.change_percent)})</span>
          </div>
        </div>

        {/* OHLC Mini Bar Grid */}
        <div className="grid grid-cols-4 gap-1.5 pt-2 border-t border-slate-800/80 text-[10px] font-mono">
          <div className="bg-slate-900/60 p-1.5 rounded border border-slate-850">
            <span className="text-slate-500 block text-[9px]">OPEN</span>
            <span className="text-slate-300 font-medium">
              {quote.open !== undefined ? quote.open.toFixed(2) : '—'}
            </span>
          </div>
          <div className="bg-slate-900/60 p-1.5 rounded border border-slate-850">
            <span className="text-slate-500 block text-[9px]">HIGH</span>
            <span className="text-emerald-400 font-medium">
              {quote.high !== undefined ? quote.high.toFixed(2) : '—'}
            </span>
          </div>
          <div className="bg-slate-900/60 p-1.5 rounded border border-slate-850">
            <span className="text-slate-500 block text-[9px]">LOW</span>
            <span className="text-rose-400 font-medium">
              {quote.low !== undefined ? quote.low.toFixed(2) : '—'}
            </span>
          </div>
          <div className="bg-slate-900/60 p-1.5 rounded border border-slate-850">
            <span className="text-slate-500 block text-[9px]">PREV CLS</span>
            <span className="text-slate-300 font-medium">
              {quote.close !== undefined ? quote.close.toFixed(2) : '—'}
            </span>
          </div>
        </div>

        {/* Footer info: Volume & Timestamp */}
        <div className="flex items-center justify-between text-[10px] text-slate-500 font-mono pt-1">
          <span>VOL: {quote.volume ? quote.volume.toLocaleString('en-IN') : '—'}</span>
          <span className="flex items-center gap-1">
            <Clock className="h-2.5 w-2.5" />
            {quote.timestamp ? new Date(quote.timestamp).toLocaleTimeString() : 'Live'}
          </span>
        </div>
      </CardContent>
    </Card>
  )
}
