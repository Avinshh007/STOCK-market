"""
Pydantic schemas for the Instrument Master.
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class InstrumentSchema(BaseModel):
    """Schema for individual tradable instrument record."""

    model_config = ConfigDict(from_attributes=True)

    instrument_key: str = Field(..., examples=["NSE_EQ|INE002A01018"])
    exchange_token: Optional[str] = Field(None, examples=["2885"])
    tradingsymbol: str = Field(..., examples=["RELIANCE"])
    name: Optional[str] = Field(None, examples=["RELIANCE INDUSTRIES LTD"])
    exchange: str = Field(..., examples=["NSE"])
    segment: str = Field(..., examples=["NSE_EQ"])
    instrument_type: str = Field(..., examples=["EQ"])
    asset_type: str = Field(..., examples=["STOCK"])
    expiry: Optional[datetime] = None
    strike: Optional[float] = None
    tick_size: float = Field(0.05, examples=[0.05])
    lot_size: int = Field(1, examples=[1])
    freeze_quantity: Optional[int] = None
    underlying_symbol: Optional[str] = None
    last_price: Optional[float] = None


class InstrumentPaginationResponse(BaseModel):
    """Paginated instruments response."""

    total: int = Field(..., examples=[12500])
    page: int = Field(..., examples=[1])
    page_size: int = Field(..., examples=[50])
    total_pages: int = Field(..., examples=[250])
    instruments: List[InstrumentSchema]


class InstrumentSearchResponse(BaseModel):
    """Search query response."""

    query: str
    count: int
    instruments: List[InstrumentSchema]


class InstrumentSyncStatusResponse(BaseModel):
    """Instrument master synchronization status."""

    model_config = ConfigDict(from_attributes=True)

    status: str = Field(..., examples=["completed"])
    last_refreshed_at: Optional[datetime] = None
    total_instruments: int = Field(0, examples=[150000])
    stocks_count: int = Field(0, examples=[4200])
    indices_count: int = Field(0, examples=[55])
    futures_count: int = Field(0, examples=[1200])
    options_count: int = Field(0, examples=[144000])
    source_url: Optional[str] = None
    error_message: Optional[str] = None


class InstrumentRefreshResponse(BaseModel):
    """Response after triggering an instrument master refresh."""

    success: bool = Field(..., examples=[True])
    message: str = Field(..., examples=["Instrument master refreshed successfully"])
    status: str = Field(..., examples=["completed"])
    total_synced: int = Field(0, examples=[150000])
