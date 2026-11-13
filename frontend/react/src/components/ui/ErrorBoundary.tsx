import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { Button } from './Button'

interface Props {
  children: ReactNode
}

interface State {
  hasError: boolean
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  }

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught error caught by ErrorBoundary:', error, errorInfo)
  }

  private handleReset = () => {
    this.setState({ hasError: false, error: null })
    window.location.reload()
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="flex h-screen w-full items-center justify-center bg-[#0B0E14] p-4">
          <div className="max-w-md w-full rounded-lg border border-rose-800/60 bg-[#121824] p-6 shadow-xl text-center space-y-4">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-rose-950/60 border border-rose-700/50 text-rose-400">
              <AlertTriangle className="h-6 w-6" />
            </div>
            <h2 className="text-base font-semibold text-slate-100 tracking-wide">
              Frontend Terminal Encountered an Error
            </h2>
            <p className="text-xs text-slate-400 font-mono bg-slate-900 p-3 rounded border border-slate-800 text-left overflow-auto max-h-32">
              {this.state.error?.message || 'Unknown runtime error occurred.'}
            </p>
            <Button
              variant="primary"
              size="md"
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              onClick={this.handleReset}
              className="w-full"
            >
              Reload Terminal
            </Button>
          </div>
        </div>
      )
    }

    return this.props.children
  }
}
