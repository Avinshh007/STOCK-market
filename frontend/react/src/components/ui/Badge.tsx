import React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center rounded px-2 py-0.5 text-[10px] font-semibold tracking-wider uppercase transition-colors select-none font-mono',
  {
    variants: {
      variant: {
        default: 'bg-slate-800 text-slate-300 border border-slate-700',
        primary: 'bg-blue-950/80 text-blue-400 border border-blue-800/60',
        success: 'bg-emerald-950/80 text-emerald-400 border border-emerald-800/60',
        destructive: 'bg-rose-950/80 text-rose-400 border border-rose-800/60',
        warning: 'bg-amber-950/80 text-amber-400 border border-amber-800/60',
        simulated:
          'bg-amber-950/90 text-amber-300 border border-amber-600/60 animate-pulse',
        neutral: 'bg-slate-900 text-slate-400 border border-slate-800',
        outline: 'border border-slate-700 text-slate-300 bg-transparent',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {
  dot?: boolean
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant,
  dot = false,
  children,
  ...props
}) => {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props}>
      {dot && (
        <span
          className={cn('mr-1.5 h-1.5 w-1.5 rounded-full', {
            'bg-emerald-400': variant === 'success',
            'bg-rose-400': variant === 'destructive',
            'bg-amber-400': variant === 'warning' || variant === 'simulated',
            'bg-blue-400': variant === 'primary',
            'bg-slate-400': !variant || variant === 'default' || variant === 'neutral',
          })}
        />
      )}
      {children}
    </div>
  )
}
