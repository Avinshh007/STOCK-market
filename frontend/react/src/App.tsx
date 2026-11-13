import React, { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { MainLayout } from '@/components/layout/MainLayout'
import { ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { Login } from '@/pages/Login'
import { Settings } from '@/pages/Settings'
import { Dashboard } from '@/pages/modules/Dashboard'
import { MarketIntelligence } from '@/pages/modules/MarketIntelligence'
import { UpstoxAuth } from '@/pages/modules/UpstoxAuth'
import { InstrumentMaster } from '@/pages/modules/InstrumentMaster'
import { MarketDataMonitor } from '@/pages/modules/MarketDataMonitor'
import { TechnicalAnalysis } from '@/pages/modules/TechnicalAnalysis'
import { OptionsAnalytics } from '@/pages/modules/OptionsAnalytics'
import { GlobalCues } from '@/pages/modules/GlobalCues'
import { MarketBias } from '@/pages/modules/MarketBias'
import { Backtesting } from '@/pages/modules/Backtesting'
import { AlertsAndRisk } from '@/pages/modules/AlertsAndRisk'
import { DailyIntelligence } from '@/pages/modules/DailyIntelligence'
import { PaperTrading } from '@/pages/modules/PaperTrading'
import { OperationsMonitoring } from '@/pages/modules/OperationsMonitoring'
import { useAuthStore } from '@/stores/authStore'

export const App: React.FC = () => {
  const { checkAuth } = useAuthStore()

  useEffect(() => {
    // Validate stored token against backend on initial mount
    checkAuth()
  }, [checkAuth])

  return (
    <ErrorBoundary>
      <BrowserRouter>
        <Routes>
          {/* Public Authentication Route */}
          <Route path="/login" element={<Login />} />

          {/* Protected Application Routes inside Master Shell */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <MainLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="intelligence" element={<MarketIntelligence />} />
            <Route path="upstox-auth" element={<UpstoxAuth />} />
            <Route path="instruments" element={<InstrumentMaster />} />
            <Route path="market-data" element={<MarketDataMonitor />} />
            <Route path="technical-analysis" element={<TechnicalAnalysis />} />
            <Route path="options-analytics" element={<OptionsAnalytics />} />
            <Route path="options" element={<Navigate to="/options-analytics" replace />} />
            <Route path="global-cues" element={<GlobalCues />} />
            <Route path="market-bias" element={<MarketBias />} />
            <Route path="backtesting" element={<Backtesting />} />
            <Route path="alerts-and-risk" element={<AlertsAndRisk />} />
            <Route path="daily-intelligence" element={<DailyIntelligence />} />
            <Route path="paper-trading" element={<PaperTrading />} />
            <Route path="operations" element={<OperationsMonitoring />} />
            <Route path="settings" element={<Settings />} />
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </ErrorBoundary>
  )
}

export default App
