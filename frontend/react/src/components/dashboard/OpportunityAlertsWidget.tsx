import React from 'react'
import { ShieldAlert, Clock } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { formatTimestamp } from '@/lib/utils'
import type { AlertEventItem } from '@/types/market'

interface OpportunityAlertsWidgetProps {
  alerts?: AlertEventItem[]
  isLoading?: boolean
}

export const OpportunityAlertsWidget: React.FC<OpportunityAlertsWidgetProps> = ({
  alerts = [],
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

  const getSeverityBadge = (sev: string) => {
    switch (sev) {
      case 'CRITICAL':
      case 'HIGH':
        return <Badge variant="destructive">{sev}</Badge>
      case 'MEDIUM':
        return <Badge variant="warning">{sev}</Badge>
      case 'INFO':
      case 'LOW':
      default:
        return <Badge variant="primary">{sev}</Badge>
    }
  }

  return (
    <Card className="border-slate-800 bg-[#121824] select-none">
      <CardHeader className="pb-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-amber-400" />
            <CardTitle className="text-xs uppercase tracking-wider font-mono">
              Live Opportunity & Risk Signals
            </CardTitle>
          </div>
          <Badge variant="simulated" className="text-[9px]">
            {alerts.length} DETECTED
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-2">
        {alerts.length === 0 ? (
          <div className="p-4 text-center rounded bg-slate-900/40 border border-slate-800 text-slate-500 font-mono text-xs">
            No active opportunity or risk alerts detected.
          </div>
        ) : (
          <div className="space-y-2">
            {alerts.slice(0, 5).map((a) => (
              <div
                key={a.alert_id || a.id}
                className="p-2.5 rounded bg-slate-900/60 border border-slate-850 hover:border-slate-750 transition-colors space-y-1 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-100 font-mono">{a.symbol}</span>
                    <span className="text-[10px] font-mono text-slate-400 bg-slate-800 px-1 rounded">
                      {a.trigger_type}
                    </span>
                  </div>
                  {getSeverityBadge(a.severity)}
                </div>

                <p className="text-slate-300 text-[11px] leading-relaxed line-clamp-2">
                  {a.trigger_description}
                </p>

                <div className="flex items-center justify-between text-[10px] font-mono text-slate-500 pt-0.5">
                  <span>
                    Ref: {a.reference_price ? `₹${a.reference_price.toLocaleString('en-IN')}` : '—'}
                  </span>
                  <span className="flex items-center gap-1">
                    <Clock className="h-2.5 w-2.5" />
                    {formatTimestamp(a.detection_timestamp)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
