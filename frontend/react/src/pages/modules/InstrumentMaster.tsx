import React from 'react'
import { ModulePlaceholder } from '@/components/modules/ModulePlaceholder'

export const InstrumentMaster: React.FC = () => {
  return (
    <ModulePlaceholder
      moduleNumber={3}
      title="Authoritative Instrument Master"
      subtitle="Dynamic contract metadata resolution: tick sizes, lot sizes, freeze quantities, and expiries"
      provenance="REAL"
      status="HEALTHY"
      description="Maintains the authoritative security database for cash equities, index futures, and options contracts. Reconciles lot sizes and freeze limits to eliminate hardcoded execution assumptions."
      endpoints={[
        'GET /api/v1/instruments/status',
        'GET /api/v1/instruments/search',
        'GET /api/v1/instruments/{instrument_key}',
        'POST /api/v1/instruments/sync',
      ]}
    />
  )
}
