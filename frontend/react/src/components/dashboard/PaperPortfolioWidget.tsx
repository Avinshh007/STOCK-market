import React from 'react'
import { BookOpenCheck, ShieldCheck, ArrowUpRight, ArrowDownRight } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { formatCurrency, formatPercent, cn } from '@/lib/utils'
import type { PaperPositionItem, RiskLimitUsage } from '@/types/market'

interface PaperPortfolioWidgetProps {
  positions?: PaperPositionItem[]
  riskLimits?: RiskLimitUsage | null
  isLoading?: boolean
}

export const PaperPortfolioWidget: React.FC<PaperPortfolioWidgetProps> = ({
  positions = [],
  riskLimits,
  isLoading = false,
}) => {
  if (isLoading) {
    return (
      <Card className="border-slate-800 bg-[#121824] p-4">
        <div className="h-4 w-32 bg-slate-800 animate-pulse rounded mb-3" />
        <div className="h-28 w-full bg-slate-800/60 animate-pulse rounded" />
      </Card>
    )
  }

  const openPositionsCount = positions.length
  const totalExposure = riskLimits?.current_total_exposure ?? 0
  const unrealizedPnL = positions.reduce((acc, p) => acc + (p.unrealized_pnl || 0), 0)
  const realizedPnL = riskLimits?.simulated_realized_pnl ?? 0

  const isUnrealizedPos = unrealizedPnL >= 0

  return (
    <Card className="border-slate-800 bg-[#121824] select-none">
      <CardHeader className="pb-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <BookOpenCheck className="h-4 w-4 text-blue-400" />
            <CardTitle className="text-xs uppercase tracking-wider font-mono">
              Simulated Paper Portfolio
            </CardTitle>
          </div>
          <Badge variant="simulated" className="text-[9px]">
            HYPOTHETICAL / PAPER
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-3 font-mono">
        {/* Core Metric Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">OPEN POSITIONS</span>
            <span className="text-lg font-bold text-slate-100">{openPositionsCount}</span>
          </div>

          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">PORTFOLIO EXPOSURE</span>
            <span className="text-sm font-bold text-slate-100">{formatCurrency(totalExposure)}</span>
          </div>

          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">UNREALIZED MTM</span>
            <div className="flex items-center gap-1">
              {isUnrealizedPos ? (
                <ArrowUpRight className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <ArrowDownRight className="h-3.5 w-3.5 text-rose-400" />
              )}
              <span
                className={cn(
                  'text-sm font-bold',
                  isUnrealizedPos ? 'text-emerald-400' : 'text-rose-400'
                )}
              >
                {formatCurrency(unrealizedPnL)}
              </span>
            </div>
          </div>

          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">REALIZED TODAY</span>
            <span
              className={cn(
                'text-sm font-bold block',
                realizedPnL >= 0 ? 'text-emerald-400' : 'text-rose-400'
              )}
            >
              {formatCurrency(realizedPnL)}
            </span>
          </div>
        </div>

        {/* Positions Preview Table if Open Positions exist */}
        {positions.length > 0 && (
          <div className="space-y-1.5 pt-1">
            <span className="text-[10px] text-slate-400 uppercase tracking-wider block">
              Active Open Positions
            </span>
            <div className="space-y-1 text-xs">
              {positions.map((p) => (
                <div
                  key={p.position_id}
                  className="flex items-center justify-between p-2 rounded bg-slate-900/60 border border-slate-850"
                >
                  <div className="flex items-center gap-2">
                    <Badge variant={p.direction === 'BUY' ? 'success' : 'destructive'} className="text-[9px]">
                      {p.direction}
                    </Badge>
                    <span className="font-bold text-slate-200">{p.symbol}</span>
                    <span className="text-slate-500 text-[10px]">Qty: {p.quantity}</span>
                  </div>
                  <div className="text-right">
                    <span
                      className={cn(
                        'font-bold',
                        p.unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      )}
                    >
                      {formatCurrency(p.unrealized_pnl)} ({formatPercent(p.return_pct)})
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Real Money Protection Disclaimer */}
        <div className="rounded border border-emerald-950 bg-emerald-950/20 p-2 text-[10px] text-emerald-400/90 flex items-center gap-1.5">
          <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
          <span>Simulated Paper Environment: Independent of real broker accounts or live capital risk.</span>
        </div>
      </CardContent>
    </Card>
  )
}
