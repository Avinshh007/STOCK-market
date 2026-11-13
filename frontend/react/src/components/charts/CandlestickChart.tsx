import React, { useEffect, useRef, useState, useCallback } from 'react'
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  ColorType,
  LineStyle,
  IChartApi,
  ISeriesApi,
  UTCTimestamp,
} from 'lightweight-charts'

export interface ChartOverlayLine {
  id: string
  name: string
  color: string
  lineWidth?: number
  lineStyle?: number // LineStyle.Solid = 0, Dotted = 1, Dashed = 2
  data: Array<{ timestamp: string; value: number | null | undefined }>
  visible: boolean
}

export interface CandlestickChartProps {
  candles: Array<{
    timestamp: string
    open: number
    high: number
    low: number
    close: number
    volume: number
  }>
  overlays?: ChartOverlayLine[]
  height?: number
  showVolume?: boolean
  className?: string
  watermarkText?: string
}

export interface CrosshairLegendData {
  time?: string
  open?: number
  high?: number
  low?: number
  close?: number
  volume?: number
  overlays?: Record<string, number | null>
}

export const CandlestickChart: React.FC<CandlestickChartProps> = ({
  candles,
  overlays = [],
  height = 420,
  showVolume = true,
  className = '',
  watermarkText = 'SIMULATED DATA',
}) => {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const volumeSeriesRef = useRef<ISeriesApi<'Histogram'> | null>(null)
  const overlaySeriesMapRef = useRef<Map<string, ISeriesApi<'Line'>>>(new Map())

  const [legendData, setLegendData] = useState<CrosshairLegendData | null>(null)

  // Helper to parse ISO string timestamp into sorted unique UTC seconds
  const parseCandles = useCallback((rawCandles: CandlestickChartProps['candles']) => {
    const map = new Map<number, { time: UTCTimestamp; open: number; high: number; low: number; close: number; volume: number; iso: string }>()
    for (const c of rawCandles) {
      const d = new Date(c.timestamp)
      const sec = Math.floor(d.getTime() / 1000)
      if (isNaN(sec)) continue
      map.set(sec, {
        time: sec as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
        volume: c.volume,
        iso: c.timestamp,
      })
    }
    return Array.from(map.values()).sort((a, b) => (a.time as number) - (b.time as number))
  }, [])

  // Initialize Chart
  useEffect(() => {
    if (!containerRef.current) return

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: '#0B0E14' },
        textColor: '#94A3B8',
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
      },
      grid: {
        vertLines: { color: 'rgba(255, 255, 255, 0.04)' },
        horzLines: { color: 'rgba(255, 255, 255, 0.04)' },
      },
      crosshair: {
        vertLine: {
          color: 'rgba(148, 163, 184, 0.4)',
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: '#1E293B',
        },
        horzLine: {
          color: 'rgba(148, 163, 184, 0.4)',
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: '#1E293B',
        },
      },
      timeScale: {
        borderColor: '#1E293B',
        timeVisible: true,
        secondsVisible: false,
      },
      rightPriceScale: {
        borderColor: '#1E293B',
        scaleMargins: {
          top: 0.1,
          bottom: 0.2,
        },
      },
      width: containerRef.current.clientWidth,
      height,
    })

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#10B981',
      downColor: '#EF4444',
      borderVisible: false,
      wickUpColor: '#10B981',
      wickDownColor: '#EF4444',
    })

    let volumeSeries: ISeriesApi<'Histogram'> | null = null
    if (showVolume) {
      volumeSeries = chart.addSeries(HistogramSeries, {
        priceFormat: {
          type: 'volume',
        },
        priceScaleId: '', // overlay
      })
      volumeSeries.priceScale().applyOptions({
        scaleMargins: {
          top: 0.82,
          bottom: 0,
        },
      })
    }

    chartRef.current = chart
    candleSeriesRef.current = candleSeries
    volumeSeriesRef.current = volumeSeries

    // Crosshair subscription for interactive legend
    chart.subscribeCrosshairMove(param => {
      if (!param.time || !param.point) {
        setLegendData(null)
        return
      }

      const candleData = param.seriesData.get(candleSeries) as { open?: number; high?: number; low?: number; close?: number } | undefined
      const volData = volumeSeries ? (param.seriesData.get(volumeSeries) as { value?: number } | undefined) : undefined

      const overlayVals: Record<string, number | null> = {}
      overlaySeriesMapRef.current.forEach((lineSeries, id) => {
        const valObj = param.seriesData.get(lineSeries) as { value?: number } | undefined
        if (valObj && typeof valObj.value === 'number') {
          overlayVals[id] = valObj.value
        }
      })

      const dateStr = typeof param.time === 'number'
        ? new Date(param.time * 1000).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'short', timeStyle: 'short' })
        : String(param.time)

      setLegendData({
        time: dateStr,
        open: candleData?.open,
        high: candleData?.high,
        low: candleData?.low,
        close: candleData?.close,
        volume: volData?.value,
        overlays: overlayVals,
      })
    })

    // Resize Observer for responsive scaling
    const resizeObserver = new ResizeObserver(entries => {
      if (!entries || entries.length === 0 || !entries[0].contentRect) return
      const { width } = entries[0].contentRect
      if (width > 0 && chartRef.current) {
        chartRef.current.applyOptions({ width })
      }
    })
    resizeObserver.observe(containerRef.current)

    return () => {
      resizeObserver.disconnect()
      chart.remove()
      chartRef.current = null
      candleSeriesRef.current = null
      volumeSeriesRef.current = null
      overlaySeriesMapRef.current.clear()
    }
  }, [height, showVolume])

  // Update Candles and Volume
  useEffect(() => {
    if (!candleSeriesRef.current || !chartRef.current) return
    const processed = parseCandles(candles)
    if (processed.length === 0) return

    const candleData = processed.map(d => ({
      time: d.time,
      open: d.open,
      high: d.high,
      low: d.low,
      close: d.close,
    }))
    candleSeriesRef.current.setData(candleData)

    if (volumeSeriesRef.current) {
      const volumeData = processed.map(d => ({
        time: d.time,
        value: d.volume,
        color: d.close >= d.open ? 'rgba(16, 185, 129, 0.35)' : 'rgba(239, 68, 68, 0.35)',
      }))
      volumeSeriesRef.current.setData(volumeData)
    }

    chartRef.current.timeScale().fitContent()
  }, [candles, parseCandles])

  // Update Overlays
  useEffect(() => {
    if (!chartRef.current) return
    const chart = chartRef.current
    const currentMap = overlaySeriesMapRef.current

    // Remove any series no longer present
    const incomingIds = new Set(overlays.filter(o => o.visible).map(o => o.id))
    currentMap.forEach((lineSeries, id) => {
      if (!incomingIds.has(id)) {
        chart.removeSeries(lineSeries)
        currentMap.delete(id)
      }
    })

    // Add or update active overlay lines
    overlays.forEach(overlay => {
      if (!overlay.visible) return

      let lineSeries = currentMap.get(overlay.id)
      if (!lineSeries) {
        lineSeries = chart.addSeries(LineSeries, {
          color: overlay.color,
          lineWidth: (overlay.lineWidth || 2) as 1 | 2 | 3 | 4,
          lineStyle: overlay.lineStyle ?? LineStyle.Solid,
          priceLineVisible: false,
          crosshairMarkerVisible: true,
        })
        currentMap.set(overlay.id, lineSeries)
      } else {
        lineSeries.applyOptions({
          color: overlay.color,
          lineWidth: (overlay.lineWidth || 2) as 1 | 2 | 3 | 4,
          lineStyle: overlay.lineStyle ?? LineStyle.Solid,
        })
      }

      // Format timestamp points and sort unique
      const map = new Map<number, { time: UTCTimestamp; value: number }>()
      for (const pt of overlay.data) {
        if (pt.value === null || pt.value === undefined || isNaN(pt.value)) continue
        const sec = Math.floor(new Date(pt.timestamp).getTime() / 1000)
        if (isNaN(sec)) continue
        map.set(sec, { time: sec as UTCTimestamp, value: pt.value })
      }
      const sortedPts = Array.from(map.values()).sort((a, b) => (a.time as number) - (b.time as number))
      lineSeries.setData(sortedPts)
    })
  }, [overlays])

  const latestCandle = candles[candles.length - 1]

  return (
    <div className={`relative bg-[#0B0E14] border border-slate-800 rounded-lg overflow-hidden flex flex-col ${className}`}>
      {/* Legend & Current Hover Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 bg-[#0E131F]/90 border-b border-slate-800/80 text-xs font-mono">
        <div className="flex items-center space-x-3 text-slate-300">
          <span className="text-slate-500">{legendData?.time || (latestCandle ? new Date(latestCandle.timestamp).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'short', timeStyle: 'short' }) : 'Live Feed')}</span>
          <div className="flex items-center space-x-2">
            <span>O: <strong className="text-slate-100">{legendData?.open?.toFixed(2) ?? latestCandle?.open?.toFixed(2) ?? '—'}</strong></span>
            <span>H: <strong className="text-emerald-400">{legendData?.high?.toFixed(2) ?? latestCandle?.high?.toFixed(2) ?? '—'}</strong></span>
            <span>L: <strong className="text-rose-400">{legendData?.low?.toFixed(2) ?? latestCandle?.low?.toFixed(2) ?? '—'}</strong></span>
            <span>C: <strong className={((legendData?.close ?? latestCandle?.close ?? 0) >= (legendData?.open ?? latestCandle?.open ?? 0)) ? 'text-emerald-400' : 'text-rose-400'}>
              {legendData?.close?.toFixed(2) ?? latestCandle?.close?.toFixed(2) ?? '—'}
            </strong></span>
            {showVolume && (
              <span>Vol: <strong className="text-sky-400">{(legendData?.volume ?? latestCandle?.volume)?.toLocaleString() ?? '—'}</strong></span>
            )}
          </div>
        </div>

        {/* Dynamic Overlay Values */}
        {legendData?.overlays && Object.keys(legendData.overlays).length > 0 && (
          <div className="flex items-center space-x-2 text-[11px]">
            {overlays.filter(o => o.visible).map(o => {
              const val = legendData.overlays?.[o.id]
              if (val === undefined || val === null) return null
              return (
                <span key={o.id} className="flex items-center space-x-1" style={{ color: o.color }}>
                  <span>{o.name}:</span>
                  <span className="font-semibold">{val.toFixed(2)}</span>
                </span>
              )
            })}
          </div>
        )}
      </div>

      {/* Chart Canvas */}
      <div className="relative w-full" style={{ height }}>
        <div ref={containerRef} className="w-full h-full" />

        {/* Subtle Watermark */}
        <div className="absolute bottom-4 left-4 pointer-events-none text-slate-800 font-bold text-sm tracking-wider select-none uppercase opacity-30">
          {watermarkText}
        </div>
      </div>
    </div>
  )
}
