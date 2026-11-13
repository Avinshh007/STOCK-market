/**
 * Type definitions for Instrument Master module.
 */

export interface InstrumentItem {
  instrument_key: string
  exchange_token?: string | null
  tradingsymbol: string
  name?: string | null
  exchange: string
  segment: string
  instrument_type: string
  asset_type: string
  expiry?: string | null
  strike?: number | null
  tick_size: number
  lot_size: number
  freeze_quantity?: number | null
  underlying_symbol?: string | null
  last_price?: number | null
}

export interface InstrumentPaginationResponse {
  total: number
  page: number
  page_size: number
  total_pages: number
  instruments: InstrumentItem[]
}

export interface InstrumentSearchResponse {
  query: string
  count: number
  instruments: InstrumentItem[]
}

export interface InstrumentSyncStatus {
  status: string
  last_refreshed_at?: string | null
  total_instruments: number
  stocks_count: number
  indices_count: number
  futures_count: number
}
