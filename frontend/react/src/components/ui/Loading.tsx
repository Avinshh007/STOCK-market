import React from 'react'
import { Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'

interface LoadingProps {
  label?: string
  className?: string
}

export const LoadingSpinner: React.FC<LoadingProps> = ({ label = 'Loading...', className }) => (
  <div className={cn('flex flex-col items-center justify-center p-8 gap-3', className)}>
    <Loader2 className="h-6 w-6 animate-spin text-blue-500" />
    <span className="text-xs text-slate-400 font-mono tracking-wider">{label}</span>
  </div>
)

interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {}

export const Skeleton: React.FC<SkeletonProps> = ({ className, ...props }) => (
  <div
    className={cn('animate-pulse rounded bg-slate-800/80 border border-slate-700/40', className)}
    {...props}
  />
)

export const CardSkeleton: React.FC = () => (
  <div className="rounded-lg border border-slate-800 bg-[#121824] p-4 space-y-3">
    <div className="flex justify-between items-center">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-4 w-16" />
    </div>
    <Skeleton className="h-10 w-full" />
    <div className="flex gap-2">
      <Skeleton className="h-4 w-20" />
      <Skeleton className="h-4 w-24" />
    </div>
  </div>
)
