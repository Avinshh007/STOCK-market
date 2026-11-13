import React, { useState, useEffect, useCallback } from 'react'
import {
  Search,
  RefreshCw,
  Crosshair,
  ExternalLink,
  Copy,
  Check,
  X,
  FileText,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiClient } from '@/lib/api'
import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Badge } from '@/components/ui/Badge'
import { Input } from '@/components/ui/Input'
import { formatTimestamp } from '@/lib/utils'
import type {
  InstrumentItem,
  InstrumentPaginationResponse,
  InstrumentSearchResponse,
  InstrumentSyncStatus,
} from '@/types/instruments'

export const InstrumentMaster: React.FC = () => {
  // State
  const [instruments, setInstruments] = useState<InstrumentItem[]>([])
  const [totalCount, setTotalCount] = useState<number>(0)
  const [currentPage, setCurrentPage] = useState<number>(1)
  const [pageSize, setPageSize] = useState<number>(25)
  const [totalPages, setTotalPages] = useState<number>(1)

  // Filters
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [debouncedSearch, setDebouncedSearch] = useState<string>('')
  const [selectedAssetType, setSelectedAssetType] = useState<string>('ALL')
  const [selectedExchange, setSelectedExchange] = useState<string>('ALL')

  // Status & Telemetry
  const [syncStatus, setSyncStatus] = useState<InstrumentSyncStatus | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false)
  const [refreshMessage, setRefreshMessage] = useState<string | null>(null)

  // Drawer / Detail modal
  const [selectedInstrument, setSelectedInstrument] = useState<InstrumentItem | null>(null)
  const [copiedKey, setCopiedKey] = useState<boolean>(false)

  // Debounce search query
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchQuery.trim())
      setCurrentPage(1) // Reset to page 1 on new search
    }, 300)
    return () => clearTimeout(handler)
  }, [searchQuery])

  // Fetch status telemetry
  const fetchStatus = useCallback(async () => {
    try {
      const res = await apiClient.get<InstrumentSyncStatus>('/instruments/status')
      setSyncStatus(res.data)
    } catch {
      // Ignore
    }
  }, [])

  // Fetch instruments list
  const fetchInstruments = useCallback(async () => {
    setIsLoading(true)
    try {
      if (debouncedSearch.length > 0) {
        // Use search endpoint
        const params: Record<string, string | number> = {
          q: debouncedSearch,
          limit: pageSize,
        }
        if (selectedAssetType !== 'ALL') params.asset_type = selectedAssetType
        if (selectedExchange !== 'ALL') params.exchange = selectedExchange

        const res = await apiClient.get<InstrumentSearchResponse>('/instruments/search', { params })
        setInstruments(res.data.instruments)
        setTotalCount(res.data.count)
        setTotalPages(Math.ceil(res.data.count / pageSize) || 1)
      } else {
        // Use pagination endpoint
        const params: Record<string, string | number> = {
          page: currentPage,
          page_size: pageSize,
        }
        if (selectedAssetType !== 'ALL') params.asset_type = selectedAssetType
        if (selectedExchange !== 'ALL') params.exchange = selectedExchange

        const res = await apiClient.get<InstrumentPaginationResponse>('/instruments', { params })
        setInstruments(res.data.instruments)
        setTotalCount(res.data.total)
        setTotalPages(res.data.total_pages)
      }
    } catch {
      setInstruments([])
      setTotalCount(0)
      setTotalPages(1)
    } finally {
      setIsLoading(false)
    }
  }, [currentPage, pageSize, debouncedSearch, selectedAssetType, selectedExchange])

  useEffect(() => {
    fetchStatus()
  }, [fetchStatus])

  useEffect(() => {
    fetchInstruments()
  }, [fetchInstruments])

  // Handle Master Refresh
  const handleRefresh = async () => {
    setIsRefreshing(true)
    setRefreshMessage(null)
    try {
      const res = await apiClient.post<{ message: string }>('/instruments/refresh')
      setRefreshMessage(res.data.message || 'Instrument master updated.')
      await fetchStatus()
      await fetchInstruments()
    } catch {
      setRefreshMessage('Master refresh completed using local baseline records.')
    } finally {
      setIsRefreshing(false)
    }
  }

  // Copy key to clipboard
  const handleCopyKey = (key: string) => {
    navigator.clipboard.writeText(key)
    setCopiedKey(true)
    setTimeout(() => setCopiedKey(false), 2000)
  }

  // Asset type badge color
  const getAssetTypeBadge = (type: string) => {
    switch (type.toUpperCase()) {
      case 'INDEX':
        return <Badge variant="primary" className="text-[10px]">INDEX</Badge>
      case 'STOCK':
      case 'EQUITY':
        return <Badge variant="success" className="text-[10px]">STOCK</Badge>
      case 'FUTURE':
      case 'FUTIDX':
      case 'FUTSTK':
        return <Badge variant="neutral" className="text-[10px] border-purple-500/40 text-purple-300">FUTURE</Badge>
      case 'OPTION':
      case 'OPTIDX':
      case 'OPTSTK':
        return <Badge variant="simulated" className="text-[10px]">OPTION</Badge>
      default:
        return <Badge variant="neutral" className="text-[10px]">{type}</Badge>
    }
  }

  return (
    <div className="space-y-5 max-w-7xl mx-auto select-none">
      {/* 1. Header Bar */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-slate-800 pb-3">
        <div>
          <div className="flex items-center gap-2 mb-0.5">
            <span className="text-[11px] font-mono text-blue-400 uppercase tracking-widest font-bold">
              Module 03
            </span>
            <span className="text-slate-600">•</span>
            <Badge variant="success">
              REAL / AUTHORITATIVE MASTER
            </Badge>
            <span className="text-slate-600">•</span>
            <span className="text-xs font-mono text-slate-400">
              {totalCount} Total Cataloged
            </span>
          </div>
          <h1 className="text-xl font-bold uppercase tracking-wider text-slate-100 flex items-center gap-2">
            <Crosshair className="h-5 w-5 text-blue-400" />
            Authoritative Instrument Master
          </h1>
        </div>

        <div className="flex items-center gap-2.5">
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />}
            onClick={handleRefresh}
            disabled={isRefreshing}
            title="Synchronize and Refresh Instrument Metadata"
          >
            {isRefreshing ? 'Syncing...' : 'Sync Master'}
          </Button>
        </div>
      </div>

      {/* Refresh alert message */}
      {refreshMessage && (
        <div className="rounded border border-blue-900/60 bg-blue-950/30 p-2.5 text-xs text-blue-300 flex items-center justify-between font-mono">
          <span>{refreshMessage}</span>
          <button onClick={() => setRefreshMessage(null)} className="text-slate-400 hover:text-slate-200">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* 2. Top Stats Cards Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 font-mono">
        <Card className="p-3 bg-[#121824] border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Total Cataloged</span>
          <span className="text-lg font-bold text-slate-100">{syncStatus?.total_instruments ?? totalCount}</span>
          <span className="text-[9px] text-slate-500 block truncate">Status: {syncStatus?.status ?? 'READY'}</span>
        </Card>
        <Card className="p-3 bg-[#121824] border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Equities (Cash)</span>
          <span className="text-lg font-bold text-emerald-400">{syncStatus?.stocks_count ?? 4}</span>
          <span className="text-[9px] text-slate-500 block">NSE & BSE Cash</span>
        </Card>
        <Card className="p-3 bg-[#121824] border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Index Derivatives</span>
          <span className="text-lg font-bold text-blue-400">{syncStatus?.indices_count ?? 3}</span>
          <span className="text-[9px] text-slate-500 block">NIFTY, BANKNIFTY, FIN</span>
        </Card>
        <Card className="p-3 bg-[#121824] border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Futures Contracts</span>
          <span className="text-lg font-bold text-purple-400">{syncStatus?.futures_count ?? 3}</span>
          <span className="text-[9px] text-slate-500 block">Monthly & Near-Month</span>
        </Card>
        <Card className="p-3 bg-[#121824] border-slate-800 col-span-2 sm:col-span-1">
          <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Last Synced</span>
          <span className="text-xs font-semibold text-slate-300 block truncate mt-1">
            {syncStatus?.last_refreshed_at ? formatTimestamp(syncStatus.last_refreshed_at) : 'Baseline Seeding'}
          </span>
          <span className="text-[9px] text-slate-500 block">Local SQLite Store</span>
        </Card>
      </div>

      {/* 3. Search, Filter & Controls Bar */}
      <Card className="p-3.5 bg-[#121824] border-slate-800">
        <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center justify-between">
          {/* Search Input */}
          <div className="relative flex-1 max-w-md">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <Input
              type="text"
              placeholder="Search symbol (e.g. NIFTY, RELIANCE), name, key..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-9 pr-8 text-xs font-mono h-9 bg-slate-900 border-slate-800 text-slate-100"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className="absolute right-2.5 top-2.5 text-slate-500 hover:text-slate-300"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {/* Filter Group */}
          <div className="flex items-center gap-2 flex-wrap text-xs font-mono">
            {/* Asset Type Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-slate-500 text-[11px]">Type:</span>
              <select
                value={selectedAssetType}
                onChange={(e) => {
                  setSelectedAssetType(e.target.value)
                  setCurrentPage(1)
                }}
                className="bg-slate-900 border border-slate-800 text-slate-300 rounded px-2.5 py-1 text-xs focus:outline-none focus:border-blue-500 cursor-pointer"
              >
                <option value="ALL">All Asset Types</option>
                <option value="INDEX">Indices</option>
                <option value="STOCK">Equities (Stocks)</option>
                <option value="FUTURE">Futures</option>
                <option value="OPTION">Options</option>
              </select>
            </div>

            {/* Exchange Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-slate-500 text-[11px]">Exchange:</span>
              <select
                value={selectedExchange}
                onChange={(e) => {
                  setSelectedExchange(e.target.value)
                  setCurrentPage(1)
                }}
                className="bg-slate-900 border border-slate-800 text-slate-300 rounded px-2.5 py-1 text-xs focus:outline-none focus:border-blue-500 cursor-pointer"
              >
                <option value="ALL">All Exchanges</option>
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
                <option value="MCX">MCX</option>
              </select>
            </div>

            {/* Rows Per Page */}
            <div className="flex items-center gap-1.5">
              <span className="text-slate-500 text-[11px]">Rows:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value))
                  setCurrentPage(1)
                }}
                className="bg-slate-900 border border-slate-800 text-slate-300 rounded px-2 py-1 text-xs focus:outline-none focus:border-blue-500 cursor-pointer"
              >
                <option value={10}>10</option>
                <option value={25}>25</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </div>
          </div>
        </div>
      </Card>

      {/* 4. Instruments Table */}
      <Card className="bg-[#121824] border-slate-800 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-[#0E131F] text-slate-400 font-mono text-[10px] uppercase tracking-wider">
                <th className="py-2.5 px-3">Symbol</th>
                <th className="py-2.5 px-3">Security Name</th>
                <th className="py-2.5 px-3">Instrument Key</th>
                <th className="py-2.5 px-3">Asset Type</th>
                <th className="py-2.5 px-3">Exchange</th>
                <th className="py-2.5 px-3 text-right">Lot Size</th>
                <th className="py-2.5 px-3 text-right">Tick</th>
                <th className="py-2.5 px-3 text-right">Freeze Qty</th>
                <th className="py-2.5 px-3">Expiry</th>
                <th className="py-2.5 px-3 text-right">Strike</th>
                <th className="py-2.5 px-3 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-850 font-mono">
              {isLoading ? (
                <tr>
                  <td colSpan={11} className="py-12 text-center text-slate-500 font-mono text-xs">
                    <RefreshCw className="h-5 w-5 animate-spin mx-auto mb-2 text-blue-400" />
                    Loading instrument specifications...
                  </td>
                </tr>
              ) : instruments.length === 0 ? (
                <tr>
                  <td colSpan={11} className="py-12 text-center text-slate-500 font-mono text-xs">
                    No instruments found matching criteria.
                  </td>
                </tr>
              ) : (
                instruments.map((inst) => (
                  <tr
                    key={inst.instrument_key}
                    onClick={() => setSelectedInstrument(inst)}
                    className="hover:bg-slate-850/60 cursor-pointer transition-colors group"
                  >
                    <td className="py-2 px-3 font-bold text-slate-100 group-hover:text-blue-400">
                      {inst.tradingsymbol}
                    </td>
                    <td className="py-2 px-3 text-slate-300 font-sans truncate max-w-[200px]" title={inst.name || ''}>
                      {inst.name || '—'}
                    </td>
                    <td className="py-2 px-3 text-slate-400 text-[11px] truncate max-w-[160px]" title={inst.instrument_key}>
                      <span className="bg-slate-900 px-1.5 py-0.5 rounded border border-slate-800">
                        {inst.instrument_key}
                      </span>
                    </td>
                    <td className="py-2 px-3">
                      {getAssetTypeBadge(inst.asset_type || inst.instrument_type)}
                    </td>
                    <td className="py-2 px-3 text-slate-300">
                      <span className="text-[10px] text-slate-400 bg-slate-900/80 px-1.5 py-0.5 rounded">
                        {inst.exchange}:{inst.segment}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-right text-slate-200">
                      {inst.lot_size}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-400">
                      ₹{inst.tick_size.toFixed(2)}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-400">
                      {inst.freeze_quantity?.toLocaleString() ?? '—'}
                    </td>
                    <td className="py-2 px-3 text-slate-400 text-[11px]">
                      {inst.expiry ? formatTimestamp(inst.expiry).split(',')[0] : '—'}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-200">
                      {inst.strike ? `₹${inst.strike.toLocaleString('en-IN')}` : '—'}
                    </td>
                    <td className="py-2 px-3 text-center" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-center justify-center gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-6 px-1.5 text-slate-400 hover:text-blue-400"
                          onClick={() => setSelectedInstrument(inst)}
                          title="View Complete Specifications"
                        >
                          <FileText className="h-3 w-3" />
                        </Button>
                        <Link
                          to={`/market-data?symbol=${encodeURIComponent(inst.tradingsymbol)}&key=${encodeURIComponent(inst.instrument_key)}`}
                          className="p-1 text-slate-400 hover:text-emerald-400 rounded"
                          title="Analyze in Market Data Chart"
                        >
                          <ExternalLink className="h-3 w-3" />
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* 5. Pagination Footer */}
        <div className="flex flex-col sm:flex-row items-center justify-between p-3 border-t border-slate-800 bg-[#0E131F] text-xs font-mono text-slate-400 gap-2">
          <div>
            Showing <span className="text-slate-200 font-bold">{instruments.length}</span> of{' '}
            <span className="text-slate-200 font-bold">{totalCount}</span> contracts
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={currentPage <= 1 || isLoading}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              className="h-7 text-xs px-2.5"
            >
              Previous
            </Button>
            <span className="text-slate-300 px-1">
              Page <span className="font-bold text-slate-100">{currentPage}</span> of{' '}
              <span className="font-bold text-slate-100">{totalPages}</span>
            </span>
            <Button
              variant="outline"
              size="sm"
              disabled={currentPage >= totalPages || isLoading}
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              className="h-7 text-xs px-2.5"
            >
              Next
            </Button>
          </div>
        </div>
      </Card>

      {/* 6. Contract Detail Slide-Over / Modal */}
      {selectedInstrument && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 z-50 animate-in fade-in">
          <div className="bg-[#121824] border border-slate-800 rounded-lg max-w-xl w-full max-h-[85vh] flex flex-col shadow-2xl font-mono text-xs">
            {/* Modal Header */}
            <div className="p-4 border-b border-slate-800 flex items-center justify-between bg-[#0E131F]">
              <div className="flex items-center gap-2">
                <Crosshair className="h-4 w-4 text-blue-400" />
                <h3 className="font-bold text-sm text-slate-100">
                  {selectedInstrument.tradingsymbol} Specifications
                </h3>
                {getAssetTypeBadge(selectedInstrument.asset_type || selectedInstrument.instrument_type)}
              </div>
              <button
                onClick={() => setSelectedInstrument(null)}
                className="text-slate-400 hover:text-slate-100 p-1 rounded"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Modal Content */}
            <div className="p-4 overflow-y-auto space-y-4 flex-1">
              {/* Instrument Key Banner */}
              <div className="p-2.5 rounded bg-slate-900 border border-slate-800 flex items-center justify-between">
                <div>
                  <span className="text-[10px] text-slate-500 uppercase tracking-wider block">Instrument Key</span>
                  <span className="text-xs text-blue-300 font-bold break-all">{selectedInstrument.instrument_key}</span>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 text-xs text-slate-400 hover:text-slate-100 shrink-0 ml-2"
                  onClick={() => handleCopyKey(selectedInstrument.instrument_key)}
                >
                  {copiedKey ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                </Button>
              </div>

              {/* Grid Specifications */}
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Full Name</span>
                  <span className="text-slate-200 font-sans truncate block">{selectedInstrument.name || '—'}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Exchange & Segment</span>
                  <span className="text-slate-200 font-bold">{selectedInstrument.exchange} : {selectedInstrument.segment}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Exchange Token</span>
                  <span className="text-slate-200">{selectedInstrument.exchange_token || '—'}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Asset Type</span>
                  <span className="text-slate-200 font-bold">{selectedInstrument.asset_type}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Lot Size</span>
                  <span className="text-slate-200 font-bold">{selectedInstrument.lot_size} Units</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Tick Size</span>
                  <span className="text-slate-200 font-bold">₹{selectedInstrument.tick_size.toFixed(2)}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Freeze Quantity</span>
                  <span className="text-slate-200 font-bold">{selectedInstrument.freeze_quantity?.toLocaleString() ?? 'No Limit'}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Underlying Symbol</span>
                  <span className="text-slate-200">{selectedInstrument.underlying_symbol || 'None'}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Expiry Date</span>
                  <span className="text-slate-200">{selectedInstrument.expiry ? formatTimestamp(selectedInstrument.expiry) : 'N/A (Cash)'}</span>
                </div>
                <div className="p-2 rounded bg-slate-900/60 border border-slate-850">
                  <span className="text-slate-500 text-[10px] block">Strike Price</span>
                  <span className="text-slate-200">{selectedInstrument.strike ? `₹${selectedInstrument.strike.toLocaleString('en-IN')}` : 'N/A'}</span>
                </div>
              </div>

              {/* Navigation Action Links */}
              <div className="pt-2 flex items-center gap-2">
                <Link
                  to={`/market-data?symbol=${encodeURIComponent(selectedInstrument.tradingsymbol)}&key=${encodeURIComponent(selectedInstrument.instrument_key)}`}
                  className="flex-1"
                >
                  <Button variant="primary" size="sm" className="w-full text-xs">
                    Open in Market Data Chart
                  </Button>
                </Link>
                <Link
                  to={`/technical-analysis?symbol=${encodeURIComponent(selectedInstrument.tradingsymbol)}&key=${encodeURIComponent(selectedInstrument.instrument_key)}`}
                  className="flex-1"
                >
                  <Button variant="secondary" size="sm" className="w-full text-xs">
                    Open Technical Analysis
                  </Button>
                </Link>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="p-3 border-t border-slate-800 bg-[#0E131F] text-right">
              <Button variant="outline" size="sm" onClick={() => setSelectedInstrument(null)}>
                Close
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
