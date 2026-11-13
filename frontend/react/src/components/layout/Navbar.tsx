import React, { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  LogOut,
  User,
  Shield,
  Server,
  AlertCircle,
} from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'
import { useHealthStore } from '@/stores/healthStore'
import { StatusIndicator } from '@/components/ui/StatusIndicator'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'

export const Navbar: React.FC = () => {
  const navigate = useNavigate()
  const { user, logout } = useAuthStore()
  const { status, latencyMs, startPolling } = useHealthStore()

  useEffect(() => {
    // Start backend health check polling
    const cleanup = startPolling(15000)
    return cleanup
  }, [startPolling])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const getRoleBadgeVariant = (role?: string) => {
    switch (role) {
      case 'ADMIN':
        return 'primary'
      case 'OPERATOR':
        return 'success'
      case 'VIEWER':
      default:
        return 'neutral'
    }
  }

  return (
    <header className="flex h-14 items-center justify-between border-b border-slate-800 bg-[#0E131F]/90 backdrop-blur px-5 select-none z-10">
      {/* Left: Environment & Provenance Badges */}
      <div className="flex items-center gap-3">
        {/* Market Data Provenance Badge */}
        <Badge variant="simulated" className="text-[10px] tracking-wider py-1 px-2.5">
          <AlertCircle className="mr-1.5 h-3 w-3 text-amber-400" />
          SIMULATED TEST DATA
        </Badge>

        {/* Broker Connection State */}
        <Badge variant="neutral" className="hidden sm:inline-flex text-[10px]">
          BROKER: SIMULATED_NO_BROKER
        </Badge>
      </div>

      {/* Right: Backend Connectivity, Operator Profile & Logout */}
      <div className="flex items-center gap-4">
        {/* Backend Connectivity Status */}
        <div className="flex items-center gap-1.5" title="Backend Health Status">
          <Server className="h-3.5 w-3.5 text-slate-400" />
          <StatusIndicator
            status={status}
            label={
              status === 'CONNECTED'
                ? `API ${latencyMs !== null ? `${latencyMs}ms` : 'OK'}`
                : status === 'CHECKING'
                ? 'CONNECTING...'
                : 'OFFLINE'
            }
          />
        </div>

        {/* Separator */}
        <div className="h-4 w-px bg-slate-800" />

        {/* Operator Profile */}
        {user ? (
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-1.5">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-800 text-slate-200 border border-slate-700">
                <User className="h-3.5 w-3.5" />
              </div>
              <div className="flex flex-col text-left">
                <span className="text-xs font-semibold text-slate-100 leading-none">
                  {user.username}
                </span>
                <span className="text-[9px] font-mono text-slate-400 leading-tight">
                  ID: #{user.id}
                </span>
              </div>
            </div>

            {/* Role Badge */}
            <Badge
              variant={getRoleBadgeVariant(user.role)}
              className="text-[10px] py-0.5 px-2"
            >
              <Shield className="mr-1 h-2.5 w-2.5" />
              {user.role}
            </Badge>

            {/* Logout Button */}
            <Button
              variant="ghost"
              size="sm"
              onClick={handleLogout}
              className="text-slate-400 hover:text-rose-400 hover:bg-rose-950/30 h-7 px-2"
              title="End Administrator Session"
            >
              <LogOut className="h-3.5 w-3.5" />
            </Button>
          </div>
        ) : (
          <Button
            variant="primary"
            size="sm"
            onClick={() => navigate('/login')}
          >
            Administrator Login
          </Button>
        )}
      </div>
    </header>
  )
}
