import React from 'react'
import { cn } from '@/lib/utils'

export type IndicatorState =
  | 'CONNECTED'
  | 'DISCONNECTED'
  | 'CHECKING'
  | 'LIVE'
  | 'SIMULATED'
  | 'STALE'
  | 'WARNING'

interface StatusIndicatorProps {
  status: IndicatorState
  label?: string
  pulse?: boolean
  className?: string
}

export const StatusIndicator: React.FC<StatusIndicatorProps> = ({
  status,
  label,
  pulse = true,
  className,
}) => {
  const getColors = () => {
    switch (status) {
      case 'CONNECTED':
      case 'LIVE':
        return {
          dot: 'bg-emerald-400',
          ping: 'bg-emerald-400',
          text: 'text-emerald-400',
          border: 'border-emerald-500/30',
          bg: 'bg-emerald-950/40',
        }
      case 'CHECKING':
        return {
          dot: 'bg-blue-400',
          ping: 'bg-blue-400',
          text: 'text-blue-400',
          border: 'border-blue-500/30',
          bg: 'bg-blue-950/40',
        }
      case 'SIMULATED':
      case 'WARNING':
        return {
          dot: 'bg-amber-400',
          ping: 'bg-amber-400',
          text: 'text-amber-400',
          border: 'border-amber-500/30',
          bg: 'bg-amber-950/40',
        }
      case 'STALE':
        return {
          dot: 'bg-amber-500',
          ping: 'bg-amber-500',
          text: 'text-amber-500',
          border: 'border-amber-600/30',
          bg: 'bg-amber-950/30',
        }
      case 'DISCONNECTED':
      default:
        return {
          dot: 'bg-rose-500',
          ping: 'bg-rose-500',
          text: 'text-rose-400',
          border: 'border-rose-500/30',
          bg: 'bg-rose-950/40',
        }
    }
  }

  const colors = getColors()

  return (
    <div
      className={cn(
        'inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-mono border',
        colors.border,
        colors.bg,
        className
      )}
    >
      <span className="relative flex h-2 w-2">
        {pulse && (
          <span
            className={cn(
              'animate-ping absolute inline-flex h-full w-full rounded-full opacity-75',
              colors.ping
            )}
          />
        )}
        <span className={cn('relative inline-flex rounded-full h-2 w-2', colors.dot)} />
      </span>
      {label && <span className={cn('font-medium leading-none', colors.text)}>{label}</span>}
    </div>
  )
}
