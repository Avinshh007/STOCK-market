import React, { useState } from 'react'
import {
  User,
  Shield,
  Server,
  Key,
  Monitor,
  CheckCircle,
  Copy,
  ExternalLink,
} from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'
import { useHealthStore } from '@/stores/healthStore'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'
import { StatusIndicator } from '@/components/ui/StatusIndicator'
import { API_BASE_URL, getStoredToken } from '@/lib/api'
import { formatTimestamp } from '@/lib/utils'

export const Settings: React.FC = () => {
  const { user, expiresAt, logout } = useAuthStore()
  const { status, latencyMs, lastChecked, version, environment } = useHealthStore()
  const [copied, setCopied] = useState(false)

  const activeToken = getStoredToken()

  const copyTokenPrefix = () => {
    if (!activeToken) return
    navigator.clipboard.writeText(activeToken.slice(0, 16) + '...')
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Page Title & Breadcrumbs */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 border-b border-slate-800 pb-4">
        <div>
          <h1 className="text-xl font-bold uppercase tracking-wider text-slate-100">
            Operator Settings & Terminal Diagnostics
          </h1>
          <p className="text-xs text-slate-400 font-mono mt-0.5">
            System configuration, active session telemetry, and role authorization boundaries
          </p>
        </div>
        <Button
          variant="destructive"
          size="sm"
          onClick={() => logout()}
          className="text-xs tracking-wider"
        >
          Terminate Session
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* 1. Active Operator Profile */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-100">
                <User className="h-4 w-4 text-blue-400" />
                <CardTitle className="text-sm uppercase tracking-wide">
                  Operator Identity
                </CardTitle>
              </div>
              <Badge variant="primary">ID #{user?.id ?? '—'}</Badge>
            </div>
            <CardDescription>
              Authenticated session parameters verified against SQLite database
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 font-mono text-xs">
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Username:</span>
              <span className="font-semibold text-slate-100">{user?.username}</span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Assigned Role:</span>
              <Badge
                variant={
                  user?.role === 'ADMIN'
                    ? 'primary'
                    : user?.role === 'OPERATOR'
                    ? 'success'
                    : 'neutral'
                }
              >
                <Shield className="mr-1 h-3 w-3" />
                {user?.role}
              </Badge>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Account Status:</span>
              <Badge variant="success" dot>
                {user?.is_active ? 'ACTIVE' : 'INACTIVE'}
              </Badge>
            </div>
            <div className="flex justify-between items-center py-1.5">
              <span className="text-slate-400 font-sans">Account Created:</span>
              <span className="text-slate-300">{formatTimestamp(user?.created_at)}</span>
            </div>
          </CardContent>
        </Card>

        {/* 2. Role Permissions Matrix */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2 text-slate-100">
              <Shield className="h-4 w-4 text-purple-400" />
              <CardTitle className="text-sm uppercase tracking-wide">
                Authorization Scope
              </CardTitle>
            </div>
            <CardDescription>
              Active role access rights enforced strictly by the FastAPI backend
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            <div className="p-2.5 rounded bg-slate-900 border border-slate-800 space-y-1.5">
              <div className="flex items-center gap-2">
                <CheckCircle className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                <span className="font-medium text-slate-200">Read & Observability Dashboards</span>
              </div>
              <p className="text-[11px] text-slate-400 pl-5.5">
                Authorized for VIEWER, OPERATOR, and ADMIN across all 14 intelligence modules.
              </p>
            </div>

            <div className="p-2.5 rounded bg-slate-900 border border-slate-800 space-y-1.5">
              <div className="flex items-center gap-2">
                {user?.role === 'ADMIN' || user?.role === 'OPERATOR' ? (
                  <CheckCircle className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                ) : (
                  <span className="h-3.5 w-3.5 rounded-full bg-slate-800 text-slate-500 text-[10px] flex items-center justify-center font-mono">
                    ✕
                  </span>
                )}
                <span className="font-medium text-slate-200">
                  Paper Trading & Safety Kill Switch
                </span>
              </div>
              <p className="text-[11px] text-slate-400 pl-5.5">
                Authorized for OPERATOR and ADMIN. Blocks order submissions for VIEWER with HTTP 403.
              </p>
            </div>

            <div className="p-2.5 rounded bg-slate-900 border border-slate-800 space-y-1.5">
              <div className="flex items-center gap-2">
                {user?.role === 'ADMIN' ? (
                  <CheckCircle className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                ) : (
                  <span className="h-3.5 w-3.5 rounded-full bg-slate-800 text-slate-500 text-[10px] flex items-center justify-center font-mono">
                    ✕
                  </span>
                )}
                <span className="font-medium text-slate-200">
                  Disaster Recovery & Backup Restore
                </span>
              </div>
              <p className="text-[11px] text-slate-400 pl-5.5">
                Restricted to ADMIN only. Non-admin restore requests are rejected with HTTP 403.
              </p>
            </div>
          </CardContent>
        </Card>

        {/* 3. Backend Connectivity Telemetry */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-100">
                <Server className="h-4 w-4 text-emerald-400" />
                <CardTitle className="text-sm uppercase tracking-wide">
                  Backend API Telemetry
                </CardTitle>
              </div>
              <StatusIndicator status={status} />
            </div>
            <CardDescription>
              Local Python FastAPI service monitoring and endpoint configuration
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 font-mono text-xs">
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">API Endpoint:</span>
              <span className="text-blue-400 text-[11px]">{API_BASE_URL}</span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Round-Trip Latency:</span>
              <span className="text-emerald-400 font-semibold">
                {latencyMs !== null ? `${latencyMs} ms` : '—'}
              </span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Backend Version:</span>
              <span className="text-slate-200">{version || '0.1.0'}</span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Environment:</span>
              <span className="text-slate-200 uppercase">{environment || 'development'}</span>
            </div>
            <div className="flex justify-between items-center py-1.5">
              <span className="text-slate-400 font-sans">Last Heartbeat:</span>
              <span className="text-slate-300">
                {lastChecked ? lastChecked.toLocaleTimeString() : '—'}
              </span>
            </div>
          </CardContent>
        </Card>

        {/* 4. Session & Storage Telemetry */}
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2 text-slate-100">
              <Key className="h-4 w-4 text-amber-400" />
              <CardTitle className="text-sm uppercase tracking-wide">
                Session Token Security
              </CardTitle>
            </div>
            <CardDescription>
              Bearer session token storage and automatic expiration parameters
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 font-mono text-xs">
            <div className="space-y-1 py-1 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans block text-[11px]">
                Bearer Token (Prefix Masked):
              </span>
              <div className="flex items-center justify-between rounded bg-slate-900 px-2.5 py-1.5 border border-slate-800">
                <span className="text-slate-300">
                  {activeToken ? `${activeToken.slice(0, 16)}••••••••••••` : 'None'}
                </span>
                {activeToken && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={copyTokenPrefix}
                    className="h-6 px-1.5 text-[10px]"
                  >
                    <Copy className="h-3 w-3 mr-1" />
                    {copied ? 'Copied' : 'Copy'}
                  </Button>
                )}
              </div>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Session Expiration:</span>
              <span className="text-amber-400">{formatTimestamp(expiresAt)}</span>
            </div>
            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/60">
              <span className="text-slate-400 font-sans">Client Storage:</span>
              <span className="text-slate-200">SessionStorage (Isolated)</span>
            </div>
            <div className="flex justify-between items-center py-1.5">
              <span className="text-slate-400 font-sans">Interactive Docs:</span>
              <a
                href="http://127.0.0.1:8000/docs"
                target="_blank"
                rel="noreferrer"
                className="text-blue-400 hover:text-blue-300 flex items-center gap-1 font-sans text-xs"
              >
                Swagger API UI
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Terminal Theme & UI Preferences Notice */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2 text-slate-100">
            <Monitor className="h-4 w-4 text-blue-400" />
            <CardTitle className="text-sm uppercase tracking-wide">
              Interface Display Standard
            </CardTitle>
          </div>
          <CardDescription>
            High-contrast dark financial terminal layout optimized for desktop trading inspection
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs text-slate-300">
          <p>
            The Market Analyzer frontend conforms strictly to institutional trading specifications:
          </p>
          <ul className="list-disc pl-5 space-y-1 text-slate-400">
            <li>Dark Navy / Charcoal background palette (<code className="text-slate-200">#0B0E14</code> / <code className="text-slate-200">#121824</code>) eliminates screen glare during long trading sessions.</li>
            <li>Monospace typography (<code className="text-slate-200">font-mono</code>) guarantees vertical alignment for numeric prices, lot sizes, and option Greeks.</li>
            <li>Color-coded movement: Emerald green (<code className="text-emerald-400">#10B981</code>) for bullish price action, Crimson (<code className="text-rose-400">#EF4444</code>) for bearish, and Amber (<code className="text-amber-400">#F59E0B</code>) for heuristic alerts.</li>
            <li>All live broker routing is disabled; synthetic feeds are branded prominently with <Badge variant="simulated">SIMULATED TEST DATA</Badge>.</li>
          </ul>
        </CardContent>
      </Card>
    </div>
  )
}
