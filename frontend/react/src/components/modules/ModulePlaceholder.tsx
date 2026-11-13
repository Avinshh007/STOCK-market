import React from 'react'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Layers, Database, ArrowRight } from 'lucide-react'

export interface ModulePlaceholderProps {
  moduleNumber: number
  title: string
  subtitle: string
  endpoints: string[]
  provenance?: 'SIMULATED' | 'MIXED' | 'REAL' | 'UNKNOWN'
  status?: string
  description: string
  children?: React.ReactNode
}

export const ModulePlaceholder: React.FC<ModulePlaceholderProps> = ({
  moduleNumber,
  title,
  subtitle,
  endpoints,
  provenance = 'SIMULATED',
  status = 'OPERATIONAL',
  description,
  children,
}) => {
  return (
    <div className="space-y-5 max-w-5xl mx-auto select-none">
      {/* Module Title Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[11px] font-mono text-blue-400 uppercase tracking-widest font-bold">
              Architecture Module {moduleNumber}
            </span>
            <span className="text-slate-600">•</span>
            <Badge variant="primary" className="text-[10px]">
              {status}
            </Badge>
          </div>
          <h1 className="text-xl font-bold uppercase tracking-wider text-slate-100">{title}</h1>
          <p className="text-xs text-slate-400 font-mono mt-0.5">{subtitle}</p>
        </div>

        <Badge variant={provenance === 'SIMULATED' ? 'simulated' : 'warning'} className="py-1 px-3">
          PROVENANCE: {provenance}
        </Badge>
      </div>

      {/* Main Module Specification Card */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2 text-slate-100">
            <Layers className="h-4 w-4 text-blue-400" />
            <CardTitle className="text-sm uppercase tracking-wide">
              Module Functional Overview
            </CardTitle>
          </div>
          <CardDescription>{description}</CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {children}

          {/* Bound Backend Endpoints */}
          <div className="rounded border border-slate-800 bg-slate-900/80 p-3 space-y-2">
            <div className="flex items-center gap-1.5 text-xs text-slate-300 font-semibold tracking-wide">
              <Database className="h-3.5 w-3.5 text-blue-400" />
              <span>Target FastAPI REST Endpoints (Phase 0–12A.2)</span>
            </div>
            <div className="space-y-1 font-mono text-[11px]">
              {endpoints.map((ep, idx) => (
                <div
                  key={idx}
                  className="flex items-center gap-2 text-slate-300 bg-slate-950/60 px-2.5 py-1.5 rounded border border-slate-850"
                >
                  <ArrowRight className="h-3 w-3 text-slate-500 shrink-0" />
                  <span className="truncate">{ep}</span>
                </div>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
