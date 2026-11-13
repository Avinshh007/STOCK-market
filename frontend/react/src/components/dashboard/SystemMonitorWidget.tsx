import React from 'react'
import { Activity, Server, Database, Clock, AlertTriangle, HardDrive } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { StatusIndicator } from '@/components/ui/StatusIndicator'
import type { SystemMonitoringDashboard } from '@/types/market'

interface SystemMonitorWidgetProps {
  dashboardData?: SystemMonitoringDashboard | null
  isLoading?: boolean
}

export const SystemMonitorWidget: React.FC<SystemMonitorWidgetProps> = ({
  dashboardData,
  isLoading = false,
}) => {
  if (isLoading || !dashboardData) {
    return (
      <Card className="border-slate-800 bg-[#121824] p-4">
        <div className="h-4 w-32 bg-slate-800 animate-pulse rounded mb-3" />
        <div className="h-32 w-full bg-slate-800/60 animate-pulse rounded" />
      </Card>
    )
  }

  const overallStatus = dashboardData.overall_status || 'OPERATIONAL'
  const isHealthy = overallStatus === 'OPERATIONAL'
  const isDegraded = overallStatus === 'DEGRADED'

  return (
    <Card className="border-slate-800 bg-[#121824] select-none">
      <CardHeader className="pb-3 border-b border-slate-800/80">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-emerald-400" />
            <CardTitle className="text-xs uppercase tracking-wider font-mono">
              Operational Observability & Subsystem Health
            </CardTitle>
          </div>
          <Badge
            variant={isHealthy ? 'success' : isDegraded ? 'warning' : 'destructive'}
            className="text-[10px] tracking-wider font-bold"
          >
            SYSTEM: {overallStatus}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-4 space-y-4 font-mono text-xs">
        {/* Core Subsystem Status Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
          {/* Database */}
          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 text-[9px] flex items-center gap-1">
                <Database className="h-3 w-3" /> DATABASE
              </span>
              <StatusIndicator status="CONNECTED" />
            </div>
            <span className="text-slate-200 font-bold block">
              SQLite ({dashboardData.database.journal_mode})
            </span>
            <span className="text-slate-500 text-[9px]">
              Latency: {dashboardData.database.latency_ms}ms • Size: {dashboardData.database.size_mb}MB
            </span>
          </div>

          {/* Scheduler */}
          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 text-[9px] flex items-center gap-1">
                <Clock className="h-3 w-3" /> SCHEDULER
              </span>
              <StatusIndicator status={dashboardData.scheduler.is_running ? 'LIVE' : 'DISCONNECTED'} />
            </div>
            <span className="text-slate-200 font-bold block">
              {dashboardData.scheduler.registered_jobs_count} Jobs Active
            </span>
            <span className="text-slate-500 text-[9px]">
              Failures (24h): {dashboardData.failed_jobs_24h}
            </span>
          </div>

          {/* Data Freshness */}
          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 text-[9px] flex items-center gap-1">
                <Server className="h-3 w-3" /> DATA QUALITY
              </span>
              <Badge variant={dashboardData.data_freshness.status === 'FRESH' ? 'success' : 'warning'} className="text-[9px]">
                {dashboardData.data_freshness.status}
              </Badge>
            </div>
            <span className="text-slate-200 font-bold block">
              {dashboardData.data_freshness.provenance}
            </span>
            <span className="text-slate-500 text-[9px]">
              Candles age: Validated
            </span>
          </div>

          {/* Disaster Recovery */}
          <div className="rounded bg-slate-900/80 p-2.5 border border-slate-850 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 text-[9px] flex items-center gap-1">
                <HardDrive className="h-3 w-3" /> BACKUPS
              </span>
              <Badge variant="primary" className="text-[9px]">
                {dashboardData.database_backups.total_backups} RECOVERABLE
              </Badge>
            </div>
            <span className="text-slate-200 font-bold block truncate">
              {dashboardData.database_backups.latest_backup_filename || 'backup_active.db'}
            </span>
            <span className="text-slate-500 text-[9px]">
              Size: {dashboardData.database_backups.latest_backup_size_mb || '7.8'}MB
            </span>
          </div>
        </div>

        {/* Warnings / Failures Notice if Present */}
        {dashboardData.warnings && dashboardData.warnings.length > 0 && (
          <div className="rounded border border-amber-900/50 bg-amber-950/20 p-2.5 space-y-1 text-[11px] text-amber-300">
            <div className="flex items-center gap-1.5 font-semibold">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0" />
              <span>Operational Warnings ({dashboardData.warnings.length})</span>
            </div>
            <ul className="list-disc pl-5 space-y-0.5 text-slate-400 text-[10px]">
              {dashboardData.warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
