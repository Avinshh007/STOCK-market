import React, { useState, useEffect } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import {
  TrendingDown,
  Lock,
  User,
  Eye,
  EyeOff,
  AlertTriangle,
  Server,
  Shield,
  Info,
} from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'
import { useHealthStore } from '@/stores/healthStore'
import { Button } from '@/components/ui/Button'
import { Input } from '@/components/ui/Input'
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '@/components/ui/Card'
import { StatusIndicator } from '@/components/ui/StatusIndicator'
import { Badge } from '@/components/ui/Badge'
import type { ApiError } from '@/lib/api'

export const Login: React.FC = () => {
  const navigate = useNavigate()
  const location = useLocation()
  const { login, isAuthenticated, error, clearError, isLoading } = useAuthStore()
  const { status, latencyMs } = useHealthStore()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(false)
  const [rateLimitTimer, setRateLimitTimer] = useState<number | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)

  // Redirect if already authenticated
  useEffect(() => {
    if (isAuthenticated) {
      const from = (location.state as { from?: { pathname?: string } })?.from?.pathname || '/dashboard'
      navigate(from, { replace: true })
    }
  }, [isAuthenticated, navigate, location])

  // Rate limit countdown effect
  useEffect(() => {
    if (rateLimitTimer === null || rateLimitTimer <= 0) return
    const timer = setInterval(() => {
      setRateLimitTimer((prev) => (prev !== null && prev > 1 ? prev - 1 : null))
    }, 1000)
    return () => clearInterval(timer)
  }, [rateLimitTimer])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    clearError()
    setLocalError(null)

    if (!username.trim()) {
      setLocalError('Please enter operator username.')
      return
    }
    if (!password) {
      setLocalError('Please enter operator password.')
      return
    }

    try {
      await login(username, password, rememberMe)
      const from = (location.state as { from?: { pathname?: string } })?.from?.pathname || '/dashboard'
      navigate(from, { replace: true })
    } catch (err: unknown) {
      const apiErr = err as ApiError
      if (apiErr.isRateLimited && apiErr.retryAfterSeconds) {
        setRateLimitTimer(apiErr.retryAfterSeconds)
      }
    }
  }

  const activeError = localError || error

  return (
    <div className="min-h-screen w-full flex flex-col justify-center items-center bg-[#0B0E14] text-slate-100 p-4 select-none relative overflow-hidden">
      {/* Decorative Grid Background Accent */}
      <div className="absolute inset-0 bg-[radial-gradient(#1E293B_1px,transparent_1px)] [background-size:24px_24px] opacity-25 pointer-events-none" />

      {/* Top Terminal Status Banner */}
      <div className="mb-6 flex items-center gap-3 z-10">
        <Badge variant="simulated" className="text-[11px] py-1 px-3">
          SIMULATED ENVIRONMENT — NO LIVE BROKER
        </Badge>
        <div className="flex items-center gap-1.5 bg-[#121824] px-2.5 py-1 rounded border border-slate-800 text-xs">
          <Server className="h-3.5 w-3.5 text-slate-400" />
          <StatusIndicator
            status={status}
            label={status === 'CONNECTED' ? `FastAPI ${latencyMs ? `${latencyMs}ms` : '200'}` : 'OFFLINE'}
          />
        </div>
      </div>

      {/* Main Authentication Card */}
      <Card className="max-w-md w-full border-slate-800 bg-[#121824] shadow-2xl relative z-10">
        <CardHeader className="text-center pb-4">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-blue-600 text-white shadow-lg shadow-blue-500/20">
            <TrendingDown className="h-6 w-6" />
          </div>
          <CardTitle className="text-base font-bold uppercase tracking-wider text-slate-100 justify-center">
            Market Analyzer Terminal
          </CardTitle>
          <CardDescription className="text-xs text-slate-400 font-mono">
            Operator Authentication & Role Verification
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {/* Error Banner */}
          {activeError && (
            <div className="rounded border border-rose-800/80 bg-rose-950/40 p-3 text-xs text-rose-300 flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
              <div className="flex-1">
                <p className="font-medium">{activeError}</p>
                {rateLimitTimer !== null && (
                  <p className="text-[11px] text-rose-400 mt-1 font-mono">
                    Rate limit active: Retrying allowed in {rateLimitTimer}s.
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Login Form */}
          <form onSubmit={handleSubmit} className="space-y-3.5">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1 tracking-wide">
                Operator Username
              </label>
              <Input
                type="text"
                placeholder="e.g. admin, operator, or viewer"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                leftIcon={<User className="h-4 w-4" />}
                autoComplete="username"
                disabled={isLoading || rateLimitTimer !== null}
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1 tracking-wide">
                Operator Password
              </label>
              <Input
                type={showPassword ? 'text' : 'password'}
                placeholder="Enter secure operator credentials"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                leftIcon={<Lock className="h-4 w-4" />}
                rightIcon={
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="cursor-pointer hover:text-slate-200"
                    tabIndex={-1}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                }
                autoComplete="current-password"
                disabled={isLoading || rateLimitTimer !== null}
              />
            </div>

            <div className="flex items-center justify-between text-xs text-slate-400 pt-1">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="rounded border-slate-700 bg-slate-900 text-blue-600 focus:ring-0 focus:ring-offset-0 cursor-pointer"
                />
                <span>Remember session</span>
              </label>
              <span className="text-[11px] font-mono text-slate-500">Local Auth Only</span>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="md"
              className="w-full text-xs font-semibold tracking-wider h-10 mt-2"
              isLoading={isLoading}
              disabled={rateLimitTimer !== null}
            >
              {rateLimitTimer !== null ? `Wait ${rateLimitTimer}s` : 'Authenticate Operator'}
            </Button>
          </form>

          {/* Role Hierarchy Reference */}
          <div className="rounded border border-slate-800/80 bg-slate-900/60 p-3 mt-4 space-y-2 text-[11px]">
            <div className="flex items-center gap-1.5 text-slate-300 font-semibold tracking-wide">
              <Shield className="h-3.5 w-3.5 text-blue-400" />
              <span>Configured Operator Roles</span>
            </div>
            <div className="grid grid-cols-3 gap-1.5 pt-1 text-center font-mono text-[10px]">
              <div className="rounded border border-purple-900/50 bg-purple-950/30 p-1.5">
                <span className="text-purple-300 font-bold block">ADMIN</span>
                <span className="text-slate-400 text-[9px]">Full Control & DR</span>
              </div>
              <div className="rounded border border-blue-900/50 bg-blue-950/30 p-1.5">
                <span className="text-blue-300 font-bold block">OPERATOR</span>
                <span className="text-slate-400 text-[9px]">Trading & Safety</span>
              </div>
              <div className="rounded border border-slate-800 bg-slate-850 p-1.5">
                <span className="text-slate-300 font-bold block">VIEWER</span>
                <span className="text-slate-400 text-[9px]">Read-Only Obs</span>
              </div>
            </div>
            <div className="flex items-center gap-1.5 text-slate-400 text-[10px] pt-1">
              <Info className="h-3 w-3 text-slate-500 shrink-0" />
              <span>Operator authentication is verified locally against SQLite.</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Terminal Footer */}
      <footer className="mt-6 text-center text-[11px] font-mono text-slate-500 z-10">
        Market Analyzer v0.1.0 • Independent Financial Intelligence & Paper Trading Engine
      </footer>
    </div>
  )
}
