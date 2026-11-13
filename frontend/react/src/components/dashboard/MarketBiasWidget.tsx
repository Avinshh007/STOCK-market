import React from 'react'
import { Compass, AlertCircle, Layers } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { cn } from '@/lib/utils'
import type { MarketBiasData, FactorBreakdown } from '@/types/market'

interface MarketBiasWidgetProps {
  biasData?: MarketBiasData | null
  isLoading?: boolean
  error?: string | null
}

export const MarketBiasWidget: React.FC<MarketBiasWidgetProps> = ({
  biasData,
  isLoading = false,
  error = null,
}) => {
  if (isLoading) {
    return (
      <Card className="border-slate-800 bg-[#121824] p-4">
        <div className="h-4 w-32 bg-slate-800 animate-pulse rounded mb-3" />
        <div className="h-20 w-full bg-slate-800/60 animate-pulse rounded" />
      </Card>
    )
  }

  if (error || !biasData) {
    return (
      <Card className="border-slate-800 bg-[#121824] p-4">
        <div className="flex items-center gap-2 text-rose-400 text-xs">
          <AlertCircle className="h-4 w-4" />
          <span>Market Bias Unavailable: {error || 'No data'}</span>
        </div>
      </Card>
    )
  }

  const score = biasData.combined_score
  const isBullish = score > 15
  const isBearish = score < -15
  const biasClassification = biasData.bias_classification || (isBullish ? 'BULLISH' : isBearish ? 'BEARISH' : 'NEUTRAL')

  // Normalize factors list
  const rawFactors = biasData.factors || biasData.factor_breakdown || []
  const factorList: FactorBreakdown[] = Array.isArray(rawFactors)
    ? rawFactors
    : Object.entries(rawFactors).map(([name, item]) => ({
        display_name: name,
        ...(item as FactorBreakdown),
      }))

  // Resolve active scenario
  const scenariosObj = biasData.scenarios as Record<string, { title?: string; breakout_level?: number | null; breakdown_level?: number | null; trigger_conditions?: string[] }> | undefined
  const activeScenario = scenariosObj
    ? scenariosObj[biasClassification] || scenariosObj['BULLISH'] || Object.values(scenariosObj)[0]
    : null

  return (
    <Card className="border-slate-800 bg-[#121824] select-none">
      <CardHeader className="pb-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Compass className="h-4 w-4 text-blue-400" />
            <CardTitle className="text-xs uppercase tracking-wider font-mono">
              Multi-Factor Market Bias ({biasData.symbol})
            </CardTitle>
          </div>
          <Badge
            variant={
              biasClassification === 'BULLISH'
                ? 'success'
                : biasClassification === 'BEARISH'
                ? 'destructive'
                : 'warning'
            }
            className="text-[10px] tracking-wider font-bold"
          >
            {biasClassification}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-4">
        {/* Composite Score Meter */}
        <div className="space-y-1.5">
          <div className="flex justify-between items-baseline text-xs font-mono">
            <span className="text-slate-400">Directional Score:</span>
            <span
              className={cn(
                'text-lg font-bold',
                score > 0 ? 'text-emerald-400' : score < 0 ? 'text-rose-400' : 'text-slate-300'
              )}
            >
              {score > 0 ? `+${score.toFixed(1)}` : score.toFixed(1)} / 100
            </span>
          </div>

          {/* Visual Bias Bar */}
          <div className="relative h-2 w-full rounded bg-slate-900 overflow-hidden border border-slate-800">
            {/* Center Zero Marker */}
            <div className="absolute left-1/2 top-0 bottom-0 w-0.5 bg-slate-600 z-10" />
            {score >= 0 ? (
              <div
                className="absolute left-1/2 top-0 bottom-0 bg-emerald-500 rounded-r"
                style={{ width: `${Math.min(score, 50)}%` }}
              />
            ) : (
              <div
                className="absolute top-0 bottom-0 bg-rose-500 rounded-l"
                style={{
                  right: '50%',
                  width: `${Math.min(Math.abs(score), 50)}%`,
                }}
              />
            )}
          </div>
        </div>

        {/* Heuristic Conviction & Factor Coverage */}
        <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
          <div className="rounded bg-slate-900/80 p-2 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">HEURISTIC CONVICTION</span>
            <span className="text-amber-400 font-bold">
              {typeof biasData.heuristic_conviction === 'number'
                ? `${(biasData.heuristic_conviction * 100).toFixed(0)}%`
                : biasData.heuristic_conviction || 'MODERATE'}
            </span>
          </div>

          <div className="rounded bg-slate-900/80 p-2 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">FACTOR COVERAGE</span>
            <span className="text-slate-200 font-bold">
              {biasData.coverage_pct ? `${biasData.coverage_pct.toFixed(0)}%` : '100%'}
            </span>
          </div>
        </div>

        {/* Factor Breakdown Weights */}
        <div className="space-y-1.5 pt-1">
          <span className="text-[10px] font-mono text-slate-400 uppercase tracking-wider block">
            Sub-Engine Factor Weights
          </span>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5 text-[10px] font-mono">
            {factorList.slice(0, 4).map((f, idx) => {
              const label = f.display_name || f.factor_name || `Factor ${idx + 1}`
              const wt = f.normalized_weight ?? f.raw_weight ?? f.weight ?? 0.25
              return (
                <div
                  key={label}
                  className="bg-slate-900/60 p-1.5 rounded border border-slate-850 flex flex-col"
                >
                  <span className="text-slate-400 capitalize truncate" title={label}>{label}</span>
                  <span
                    className={cn(
                      'font-bold',
                      f.score > 0 ? 'text-emerald-400' : f.score < 0 ? 'text-rose-400' : 'text-slate-300'
                    )}
                  >
                    {f.score > 0 ? `+${f.score.toFixed(0)}` : f.score.toFixed(0)}
                  </span>
                  <span className="text-slate-500 text-[8px]">wt: {(wt * 100).toFixed(0)}%</span>
                </div>
              )
            })}
          </div>
        </div>

        {/* Primary Conditional Scenario */}
        {activeScenario && (
          <div className="rounded border border-slate-800 bg-slate-900/60 p-2.5 text-[11px] space-y-1">
            <div className="flex items-center gap-1.5 text-slate-200 font-semibold font-mono">
              <Layers className="h-3 w-3 text-blue-400" />
              <span>Scenario: {activeScenario.title || 'Baseline Continuation'}</span>
            </div>
            {activeScenario.breakout_level && (
              <p className="text-slate-400 font-mono text-[10px]">
                Breakout Level: <span className="text-emerald-400 font-semibold">₹{activeScenario.breakout_level.toLocaleString('en-IN')}</span>
              </p>
            )}
            {activeScenario.breakdown_level && (
              <p className="text-slate-400 font-mono text-[10px]">
                Breakdown Level: <span className="text-rose-400 font-semibold">₹{activeScenario.breakdown_level.toLocaleString('en-IN')}</span>
              </p>
            )}
          </div>
        )}

        {/* Mandatory Heuristic Disclaimer */}
        <div className="rounded border border-amber-900/40 bg-amber-950/20 p-2 text-[10px] text-amber-300/80 font-mono flex items-start gap-1.5">
          <AlertCircle className="h-3 w-3 shrink-0 text-amber-400 mt-0.5" />
          <span>
            {biasData.disclaimer ||
              'Heuristic conviction reflects rule-based alignment, NOT statistically validated win probability.'}
          </span>
        </div>
      </CardContent>
    </Card>
  )
}
