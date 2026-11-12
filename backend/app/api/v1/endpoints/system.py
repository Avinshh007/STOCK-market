"""
System and architecture monitoring endpoints.
"""

from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.schemas.system import ModuleStatusSchema, SystemOverviewSchema
from backend.app.services.system_service import SystemService

router = APIRouter(prefix="/system", tags=["System Architecture"])


@router.get(
    "/modules",
    response_model=List[ModuleStatusSchema],
    status_code=status.HTTP_200_OK,
    summary="List All System Modules",
    description="Returns the status, category, and health of all 22 application modules.",
)
def list_modules(db: Session = Depends(get_db)) -> List[ModuleStatusSchema]:
    return SystemService.get_all_modules(db)


@router.get(
    "/overview",
    response_model=SystemOverviewSchema,
    status_code=status.HTTP_200_OK,
    summary="System Architecture Overview",
    description="Summarizes total registered modules, active modules, and overall system health.",
)
def get_system_overview(db: Session = Depends(get_db)) -> SystemOverviewSchema:
    return SystemService.get_system_overview(db)
