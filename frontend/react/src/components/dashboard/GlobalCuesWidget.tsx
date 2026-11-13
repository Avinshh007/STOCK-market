import React from 'react'
import { Globe, ArrowUpRight, ArrowDownRight } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { cn } from '@/lib/utils'
import type { GlobalMarketSummary, InstitutionalFlows } from '@/types/market'

interface GlobalCuesWidgetProps {
  globalData?: GlobalMarketSummary | null
  flowsData?: InstitutionalFlows | null
  isLoading?: boolean
}

export const GlobalCuesWidget: React.FC<GlobalCuesWidgetProps> = ({
  globalData,
  flowsData,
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

  const usIndices = globalData?.us_indices || []
  const commodities = globalData?.commodities || []
  const currencies = globalData?.currencies || []
  const volatility = globalData?.volatility || []
  const giftNifty = globalData?.gift_nifty

  const usdInr = currencies.find((c) => c.symbol === 'USDINR') || currencies[0]
  const indiaVix = volatility.find((v) => v.symbol === 'INDIA_VIX') || volatility[0]
  const brentCrude = commodities.find((c) => c.symbol === 'BRENT') || commodities[0]
  const gold = commodities.find((c) => c.symbol === 'GOLD')

  return (
    <Card className="border-slate-800 bg-[#121824] select-none">
      <CardHeader className="pb-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-emerald-400" />
            <CardTitle className="text-xs uppercase tracking-wider font-mono">
              Global Cues & Institutional Flows
            </CardTitle>
          </div>
          <Badge variant="neutral" className="text-[9px]">
            EOD / DELAYED
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-4">
        {/* Top Mini-Metrics: USD/INR, VIX, Crude, Gold */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 font-mono text-[11px]">
          {/* USD/INR */}
          <div className="rounded bg-slate-900/80 p-2 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">USD / INR</span>
            <div className="flex items-baseline justify-between">
              <span className="text-slate-200 font-bold">
                ₹{usdInr ? usdInr.price.toFixed(2) : '84.38'}
              </span>
              {usdInr && (
                <span
                  className={cn(
                    'text-[10px] font-semibold flex items-center',
                    usdInr.change >= 0 ? 'text-rose-400' : 'text-emerald-400'
                  )}
                >
                  {usdInr.change >= 0 ? `+${usdInr.change.toFixed(2)}` : usdInr.change.toFixed(2)}
                </span>
              )}
            </div>
          </div>

          {/* India VIX */}
          <div className="rounded bg-slate-900/80 p-2 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">INDIA VIX</span>
            <div className="flex items-baseline justify-between">
              <span className="text-slate-200 font-bold">
                {indiaVix ? indiaVix.price.toFixed(2) : '14.18'}
              </span>
              {indiaVix && (
                <span
                  className={cn(
                    'text-[10px] font-semibold',
                    indiaVix.change <= 0 ? 'text-emerald-400' : 'text-rose-400'
                  )}
                >
                  {indiaVix.change >= 0 ? `+${indiaVix.change.toFixed(2)}` : indiaVix.change.toFixed(2)}
                </span>
              )}
            </div>
          </div>

          {/* Brent Crude */}
          <div className="rounded bg-slate-900/80 p-2 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">BRENT CRUDE</span>
            <div className="flex items-baseline justify-between">
              <span className="text-slate-200 font-bold">
                ${brentCrude ? brentCrude.price.toFixed(2) : '74.29'}
              </span>
              {brentCrude && (
                <span
                  className={cn(
                    'text-[10px] font-semibold',
                    brentCrude.change_pct <= 0 ? 'text-emerald-400' : 'text-rose-400'
                  )}
                >
                  {brentCrude.change_pct >= 0
                    ? `+${brentCrude.change_pct.toFixed(1)}%`
                    : `${brentCrude.change_pct.toFixed(1)}%`}
                </span>
              )}
            </div>
          </div>

          {/* Gold */}
          <div className="rounded bg-slate-900/80 p-2 border border-slate-850">
            <span className="text-slate-500 block text-[9px]">GOLD (COMEX)</span>
            <div className="flex items-baseline justify-between">
              <span className="text-slate-200 font-bold">
                ${gold ? gold.price.toFixed(0) : '2,684'}
              </span>
              {gold && (
                <span
                  className={cn(
                    'text-[10px] font-semibold',
                    gold.change >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  )}
                >
                  +{gold.change.toFixed(1)}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* US & World Indices Table */}
        <div className="space-y-1.5">
          <span className="text-[10px] font-mono text-slate-400 uppercase tracking-wider block">
            US & Global Market Indices
          </span>
          <div className="space-y-1 font-mono text-[11px]">
            {usIndices.map((idx) => {
              const pos = idx.change >= 0
              return (
                <div
                  key={idx.symbol}
                  className="flex items-center justify-between p-2 rounded bg-slate-900/50 border border-slate-850"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-200">{idx.symbol}</span>
                    <span className="text-slate-400 text-[10px]">{idx.display_name}</span>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-slate-100 font-medium">
                      {idx.price.toLocaleString('en-US', { minimumFractionDigits: 2 })}
                    </span>
                    <span
                      className={cn(
                        'flex items-center text-[10px] font-semibold',
                        pos ? 'text-emerald-400' : 'text-rose-400'
                      )}
                    >
                      {pos ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                      {pos ? `+${idx.change_pct.toFixed(2)}%` : `${idx.change_pct.toFixed(2)}%`}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </div>

        {/* GIFT Nifty Regulatory Status Banner */}
        {giftNifty && (
          <div className="rounded border border-slate-800 bg-slate-900/60 p-2.5 flex items-center justify-between text-xs font-mono">
            <div>
              <span className="text-slate-300 font-semibold block">GIFT NIFTY 50</span>
              <span className="text-slate-500 text-[10px]">
                {giftNifty.data_source || 'Exchange feed unlicensed'}
              </span>
            </div>
            <div className="text-right">
              <Badge variant="warning" className="text-[9px]">
                {giftNifty.status_label || 'LICENSE_REQUIRED'}
              </Badge>
              <span className="text-slate-400 block text-[10px] mt-0.5">
                Ref: ₹{giftNifty.price?.toLocaleString('en-IN') || '24,815'}
              </span>
            </div>
          </div>
        )}

        {/* Institutional FII/DII Flows Summary */}
        {flowsData && (
          <div className="rounded border border-slate-800 bg-slate-900/60 p-2.5 space-y-1.5 text-xs font-mono">
            <div className="flex items-center justify-between">
              <span className="text-slate-300 font-semibold text-[11px]">
                FII / DII Net Activity ({flowsData.latest_trading_date})
              </span>
              <Badge variant="neutral" className="text-[9px]">
                {flowsData.fii_trend}
              </Badge>
            </div>
            <div className="grid grid-cols-3 gap-2 text-[10px] pt-1">
              <div>
                <span className="text-slate-500 block">FII CASH</span>
                <span
                  className={cn(
                    'font-bold',
                    flowsData.latest_fii_net >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  )}
                >
                  {flowsData.latest_fii_net >= 0
                    ? `+₹${flowsData.latest_fii_net.toFixed(0)} Cr`
                    : `-₹${Math.abs(flowsData.latest_fii_net).toFixed(0)} Cr`}
                </span>
              </div>
              <div>
                <span className="text-slate-500 block">DII CASH</span>
                <span
                  className={cn(
                    'font-bold',
                    flowsData.latest_dii_net >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  )}
                >
                  {flowsData.latest_dii_net >= 0
                    ? `+₹${flowsData.latest_dii_net.toFixed(0)} Cr`
                    : `-₹${Math.abs(flowsData.latest_dii_net).toFixed(0)} Cr`}
                </span>
              </div>
              <div>
                <span className="text-slate-500 block">COMBINED NET</span>
                <span
                  className={cn(
                    'font-bold',
                    flowsData.latest_combined_net >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  )}
                >
                  {flowsData.latest_combined_net >= 0
                    ? `+₹${flowsData.latest_combined_net.toFixed(0)} Cr`
                    : `-₹${Math.abs(flowsData.latest_combined_net).toFixed(0)} Cr`}
                </span>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
