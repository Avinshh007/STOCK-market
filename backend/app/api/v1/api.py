"""
Master API v1 router definition.
Mounts individual domain routers.
"""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    health,
    system,
    intelligence,
    upstox,
    instruments,
    market,
    analytics,
    options,
    news,
    global_market,
    market_bias,
    backtest,
    alerts,
    risk,
    safety,
    operator_auth,
    operations,
    paper_trading,
)

api_router = APIRouter()

# Mount Sub-routers
api_router.include_router(health.router)
api_router.include_router(system.router)
api_router.include_router(intelligence.router)
api_router.include_router(upstox.router)
api_router.include_router(instruments.router)
api_router.include_router(market.router)
api_router.include_router(analytics.router)
api_router.include_router(options.router)
api_router.include_router(news.router)
api_router.include_router(global_market.router)
api_router.include_router(global_market.flows_router)
api_router.include_router(market_bias.router)
api_router.include_router(backtest.router)
api_router.include_router(alerts.router)
api_router.include_router(risk.router)
api_router.include_router(safety.router)
api_router.include_router(operator_auth.router)
api_router.include_router(operations.router)
api_router.include_router(paper_trading.router, prefix="/paper-trading", tags=["Paper Trading & Strategies"])
