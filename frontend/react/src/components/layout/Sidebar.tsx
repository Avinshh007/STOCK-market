import React, { useState } from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Newspaper,
  KeyRound,
  Crosshair,
  LineChart,
  BarChart2,
  TrendingUp,
  Globe,
  Compass,
  History,
  ShieldAlert,
  Sunrise,
  BookOpenCheck,
  Activity,
  Settings,
  ChevronLeft,
  ChevronRight,
  TrendingDown,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/stores/authStore'

interface NavItem {
  name: string
  to: string
  icon: React.ElementType
  moduleNumber?: number
  roles?: ('ADMIN' | 'OPERATOR' | 'VIEWER')[]
  badge?: string
}

const NAV_ITEMS: NavItem[] = [
  { name: 'Overview / Dashboard', to: '/dashboard', icon: LayoutDashboard },
  { name: 'Market Intelligence', to: '/intelligence', icon: Newspaper, moduleNumber: 8 },
  { name: 'Upstox Auth Status', to: '/upstox-auth', icon: KeyRound, badge: 'ISOLATED' },
  { name: 'Instrument Master', to: '/instruments', icon: Crosshair, moduleNumber: 3 },
  { name: 'Market Data Monitor', to: '/market-data', icon: LineChart, moduleNumber: 4 },
  { name: 'Technical Analysis', to: '/technical-analysis', icon: BarChart2, moduleNumber: 5 },
  { name: 'Options Analytics', to: '/options-analytics', icon: TrendingUp, moduleNumber: 6 },
  { name: 'Global Cues & FII/DII', to: '/global-cues', icon: Globe, moduleNumber: 10 },
  { name: 'Market Bias Engine', to: '/market-bias', icon: Compass, moduleNumber: 12 },
  { name: 'Backtesting Engine', to: '/backtesting', icon: History, moduleNumber: 13 },
  { name: 'Alerts & Risk Center', to: '/alerts-and-risk', icon: ShieldAlert, moduleNumber: 15 },
  { name: 'Daily Intelligence', to: '/daily-intelligence', icon: Sunrise, moduleNumber: 17 },
  { name: 'Paper Trading Engine', to: '/paper-trading', icon: BookOpenCheck, moduleNumber: 11 },
  { name: 'Observability & Ops', to: '/operations', icon: Activity, moduleNumber: 14 },
  { name: 'Administrator Settings', to: '/settings', icon: Settings },
]

export const Sidebar: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false)
  const { user } = useAuthStore()

  return (
    <aside
      className={cn(
        'relative flex flex-col border-r border-slate-800 bg-[#0E131F] transition-all duration-200 select-none z-20',
        collapsed ? 'w-16' : 'w-64'
      )}
    >
      {/* Brand Header */}
      <div className="flex h-14 items-center justify-between px-3.5 border-b border-slate-800">
        {!collapsed && (
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded bg-blue-600 text-white font-bold tracking-tight shadow">
              <TrendingDown className="h-4 w-4" />
            </div>
            <div className="flex flex-col">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-100 leading-none">
                Market Analyzer
              </span>
              <span className="text-[10px] font-mono text-slate-400 leading-tight">
                Trading Terminal v0.1
              </span>
            </div>
          </div>
        )}

        {collapsed && (
          <div className="mx-auto flex h-8 w-8 items-center justify-center rounded bg-blue-600 text-white font-bold shadow">
            <TrendingDown className="h-4 w-4" />
          </div>
        )}

        <button
          onClick={() => setCollapsed(!collapsed)}
          className={cn(
            'flex h-6 w-6 items-center justify-center rounded text-slate-400 hover:bg-slate-800 hover:text-slate-100 transition-colors',
            collapsed && 'hidden'
          )}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          <ChevronLeft className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Nav Items */}
      <div className="flex-1 overflow-y-auto py-3 px-2 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3 py-2 rounded text-xs font-medium transition-colors group relative',
                  isActive
                    ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30'
                    : 'text-slate-400 hover:bg-slate-800/80 hover:text-slate-200 border border-transparent'
                )
              }
              title={collapsed ? item.name : undefined}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && (
                <span className="flex-1 truncate tracking-wide">{item.name}</span>
              )}
              {!collapsed && item.badge && (
                <span className="rounded bg-slate-800 px-1.5 py-0.2 text-[9px] font-mono text-amber-400 border border-slate-700">
                  {item.badge}
                </span>
              )}
              {collapsed && (
                <span className="absolute left-full ml-2 hidden rounded bg-slate-900 px-2 py-1 text-xs text-slate-200 shadow-md group-hover:block border border-slate-700 z-50 whitespace-nowrap">
                  {item.name}
                </span>
              )}
            </NavLink>
          )
        })}
      </div>

      {/* Collapse toggle button at bottom when collapsed */}
      {collapsed && (
        <div className="p-2 border-t border-slate-800 flex justify-center">
          <button
            onClick={() => setCollapsed(false)}
            className="flex h-7 w-7 items-center justify-center rounded text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Operator Session Tag in Sidebar Footer */}
      {!collapsed && user && (
        <div className="border-t border-slate-800 p-3 bg-slate-900/50">
          <div className="flex items-center justify-between">
            <div className="flex flex-col">
              <span className="text-[11px] font-medium text-slate-200">{user.username}</span>
              <span className="text-[10px] font-mono text-slate-400 uppercase">
                Role: {user.role}
              </span>
            </div>
            <span
              className={cn(
                'h-2 w-2 rounded-full',
                user.role === 'ADMIN'
                  ? 'bg-purple-400'
                  : user.role === 'OPERATOR'
                  ? 'bg-blue-400'
                  : 'bg-slate-400'
              )}
            />
          </div>
        </div>
      )}
    </aside>
  )
}
