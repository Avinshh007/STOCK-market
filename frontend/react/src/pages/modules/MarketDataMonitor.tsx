import React from 'react'
import { ModulePlaceholder } from '@/components/modules/ModulePlaceholder'

export const MarketDataMonitor: React.FC = () => {
  return (
    <ModulePlaceholder
      moduleNumber={4}
      title="Market Data Monitor & Streaming Feed"
      subtitle="Multi-timeframe candlestick bars, live tick generation, data quality, and WebSocket streaming"
      provenance="SIMULATED"
      status="OPERATIONAL"
      description="Visualizes historical and real-time candle series across 1m, 5m, 15m, 1h, and 1d intervals. Monitors feed freshness, latency, and data quality metrics."
      endpoints={[
        'GET /api/v1/market/status',
        'GET /api/v1/market/latest',
        'GET /api/v1/market/candles',
        'GET /api/v1/market/data-quality',
        'WebSocket ws://127.0.0.1:8000/api/v1/market/ws',
      ]}
    />
  )
}
