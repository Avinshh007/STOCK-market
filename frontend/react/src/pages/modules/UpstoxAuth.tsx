import React from 'react'
import { ModulePlaceholder } from '@/components/modules/ModulePlaceholder'
import { AlertTriangle, ShieldCheck } from 'lucide-react'

export const UpstoxAuth: React.FC = () => {
  return (
    <ModulePlaceholder
      moduleNumber={2}
      title="Broker Connectivity & Isolation Status"
      subtitle="Broker interface mode, credential guardrails, and simulated execution verification"
      provenance="SIMULATED"
      status="SIMULATED_NO_BROKER"
      description="Maintains strict broker isolation. Upstox API credentials are deliberately unconfigured; all market analysis and paper trading operate independently on local synthetic feeds."
      endpoints={[
        'GET /api/v1/upstox/status (Returns is_authenticated: False, mode: SIMULATED_NO_BROKER)',
      ]}
    >
      <div className="rounded border border-amber-800/80 bg-amber-950/30 p-4 space-y-3">
        <div className="flex items-center gap-2 text-amber-300 font-semibold text-xs tracking-wide">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />
          <span>Broker Isolation Guardrail Active</span>
        </div>
        <p className="text-xs text-slate-300 leading-relaxed">
          The Market Analyzer is currently locked in <strong className="text-amber-300">SIMULATED_NO_BROKER</strong> mode. Live broker credentials, OAuth callbacks, and real-money execution are permanently suspended. All trades and orders are routed strictly through the internal Paper Trading Engine.
        </p>
        <div className="flex items-center gap-2 text-[11px] text-emerald-400 font-mono">
          <ShieldCheck className="h-3.5 w-3.5" />
          <span>Real-money loss risk: 0.00% (Simulated execution only)</span>
        </div>
      </div>
    </ModulePlaceholder>
  )
}
