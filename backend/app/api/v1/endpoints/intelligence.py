"""
Market Intelligence Hub endpoints.
Provides source registry management and news configuration.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.core.exceptions import ResourceNotFoundError
from backend.app.schemas.intelligence import (
    IntelligenceSourceSchema,
    SourceRegistryResponse,
    SourceToggleRequest,
)
from backend.app.services.intelligence_service import IntelligenceService

router = APIRouter(prefix="/intelligence", tags=["Market Intelligence Hub"])


@router.get(
    "/sources",
    response_model=SourceRegistryResponse,
    status_code=status.HTTP_200_OK,
    summary="List Intelligence Source Registry",
    description="Returns all configured Indian, International, Official, and Aggregated data sources.",
)
def list_sources(
    category: Optional[str] = Query(None, description="Filter by category"),
    db: Session = Depends(get_db),
) -> SourceRegistryResponse:
    return IntelligenceService.get_sources(db, category=category)


@router.post(
    "/sources/{source_id}/toggle",
    response_model=IntelligenceSourceSchema,
    status_code=status.HTTP_200_OK,
    summary="Enable/Disable Source",
    description="Toggles an intelligence source active or inactive in the sync schedule.",
)
def toggle_source(
    source_id: int = Path(..., description="ID of source to update"),
    payload: SourceToggleRequest = ...,
    db: Session = Depends(get_db),
) -> IntelligenceSourceSchema:
    updated = IntelligenceService.toggle_source(db, source_id, payload.is_enabled)
    if not updated:
        raise ResourceNotFoundError(f"Source with id {source_id} not found.")
    return updated
