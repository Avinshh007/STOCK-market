"""
Custom exception hierarchy and error handling infrastructure for Market Analyzer.
"""

from typing import Any, Dict, Optional
from datetime import datetime, timezone
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from backend.app.core.logging import app_logger


class MarketAnalyzerException(Exception):
    """Base exception for all Market Analyzer custom domain errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_SERVER_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class DatabaseConnectionError(MarketAnalyzerException):
    """Raised when database connection fails."""

    def __init__(self, message: str = "Unable to connect to database", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="DATABASE_CONNECTION_ERROR",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class UpstoxAuthError(MarketAnalyzerException):
    """Raised when Upstox authentication or token validation fails."""

    def __init__(self, message: str = "Upstox authentication failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="UPSTOX_AUTH_ERROR",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class RiskGateViolationError(MarketAnalyzerException):
    """Raised when an order or action fails risk management validation."""

    def __init__(self, message: str = "Operation rejected by Risk Gate", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="RISK_GATE_VIOLATION",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class SourceUnavailableError(MarketAnalyzerException):
    """Raised when a market intelligence or news source is unreachable."""

    def __init__(self, message: str = "Intelligence source unreachable", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="SOURCE_UNAVAILABLE",
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


class ResourceNotFoundError(MarketAnalyzerException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Requested resource not found", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class ValidationError(MarketAnalyzerException):
    """Raised when request data fails semantic business validation."""

    def __init__(self, message: str = "Validation failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class BadRequestError(MarketAnalyzerException):
    """Raised when request parameters or business invariants are invalid."""

    def __init__(self, message: str = "Bad request", details: Optional[Dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="BAD_REQUEST",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers standard application-wide exception handlers on FastAPI instance."""

    @app.exception_handler(MarketAnalyzerException)
    async def market_analyzer_exception_handler(
        request: Request, exc: MarketAnalyzerException
    ) -> JSONResponse:
        app_logger.warning(
            "Domain exception: {} | Path: {} | Details: {}",
            exc.message,
            request.url.path,
            exc.details,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        app_logger.warning("Validation error on {}: {}", request.url.path, exc.errors())
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Input validation failed",
                    "details": exc.errors(),
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,
            content={
                "success": False,
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": exc.detail,
                    "details": {},
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        app_logger.opt(exception=exc).error("Unhandled internal server error on {}", request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected internal server error occurred",
                    "details": str(exc) if app.debug else {},
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
