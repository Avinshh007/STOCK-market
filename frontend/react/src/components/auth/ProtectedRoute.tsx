import React from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuthStore } from '@/stores/authStore'
import type { OperatorRole } from '@/types/auth'
import { ShieldX } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Button } from '@/components/ui/Button'

interface ProtectedRouteProps {
  children: React.ReactNode
  allowedRoles?: OperatorRole[]
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  children,
  allowedRoles,
}) => {
  const location = useLocation()
  const { isAuthenticated, user, hasRole } = useAuthStore()

  if (!isAuthenticated || !user) {
    // Redirect to login preserving destination
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  if (allowedRoles && !hasRole(allowedRoles)) {
    return (
      <div className="flex h-full min-h-[400px] w-full items-center justify-center p-6">
        <Card className="max-w-md w-full border-rose-800/60 bg-[#121824] shadow-lg">
          <CardHeader>
            <div className="flex items-center gap-2.5 text-rose-400">
              <ShieldX className="h-5 w-5" />
              <CardTitle className="text-sm uppercase tracking-wide">
                Access Restricted (HTTP 403)
              </CardTitle>
            </div>
            <CardDescription>
              Your current operator session lacks authorization for this module.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="rounded border border-slate-800 bg-slate-900 p-3 space-y-2 text-xs">
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Current Operator:</span>
                <span className="font-semibold text-slate-200">{user.username}</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Current Role:</span>
                <Badge variant="destructive">{user.role}</Badge>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">Required Role:</span>
                <div className="flex gap-1">
                  {allowedRoles.map((r) => (
                    <Badge key={r} variant="primary">
                      {r}
                    </Badge>
                  ))}
                </div>
              </div>
            </div>
            <p className="text-[11px] text-slate-400">
              To perform administrative actions such as disaster recovery database restore, please log in as an authorized operator with <code className="text-blue-400">ADMIN</code> permissions.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => window.history.back()}
              className="w-full"
            >
              Return to Previous View
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  return <>{children}</>
}
