"""
System service managing module statuses, initialization, and architecture registry.
"""

from datetime import datetime, timezone
from typing import List
from sqlalchemy.orm import Session
from backend.app.models.system import ModuleStatus
from backend.app.schemas.system import ModuleStatusSchema, SystemOverviewSchema
from backend.app.core.logging import app_logger

MODULE_CATALOG = [
    (1, "Upstox authentication", "Core", "Manages OAuth2 token lifecycle and Upstox session"),
    (2, "Instrument master", "Core", "Retrieves, updates, and maps traded equity & derivative instruments"),
    (3, "Historical market data", "Market Data", "Retrieves and caches multi-timeframe OHLCV candles"),
    (4, "Live market feed", "Market Data", "Websocket live price streamer with reconnection logic"),
    (5, "Technical analysis", "Analytics", "Multi-timeframe technical indicator calculations"),
    (6, "Options analytics", "Analytics", "Option chain analytics, Greeks, max pain, PCR"),
    (7, "Market structure", "Analytics", "Swing highs/lows, break of structure, order blocks, fair value gaps"),
    (8, "Market regime", "Analytics", "Trending vs. mean-reverting vs. volatile regime detection"),
    (9, "News intelligence", "Intelligence", "Multi-source financial news collection and Claude AI summarization"),
    (10, "Global market cues", "Intelligence", "GIFT Nifty, US markets, Asian indices, and crude/gold correlations"),
    (11, "FII/DII analysis", "Intelligence", "NSE institutional cash & derivatives flow tracking"),
    (12, "Market bias engine", "Intelligence", "Multi-factor probabilistic directional sentiment synthesis"),
    (13, "Strategy framework", "Trading", "Modular algorithmic trading strategy abstraction"),
    (14, "Backtesting", "Trading", "Event-driven historical simulation engine with slippage & fees"),
    (15, "Real-Time Alert Engine", "Alerts", "Multi-factor real-time alert and trade opportunity notification engine"),
    (16, "Risk Management & Safety Guardrails", "Risk Gate", "Independent pre-trade risk management, position sizing, and emergency kill switch"),
    (17, "Order execution", "Execution", "Broker order placement gated by Risk Management"),
    (18, "Position and P&L tracking", "Portfolio", "Real-time MTM, unrealized and realized P&L monitor"),
    (19, "Trade journal", "Portfolio", "Comprehensive trade log with entry reasoning, charts, and tagging"),
    (20, "Notifications", "System", "Telegram, email, and desktop alerts on triggers"),
    (21, "Reporting", "System", "Daily/weekly performance analytics, Sharpe/Sortino ratios, drawdowns"),
    (22, "System monitoring", "System", "Process health, latency, websocket status, and disk/memory checks"),
]


class SystemService:
    """Business logic for system modules and architectural status."""

    @staticmethod
    def seed_modules_if_empty(db: Session) -> None:
        """Seeds the 22 modules into the database if not already present."""
        try:
            existing_count = db.query(ModuleStatus).count()
            if existing_count == 0:
                app_logger.info("Seeding 22 system modules into database...")
                for num, name, category, desc in MODULE_CATALOG:
                    mod = ModuleStatus(
                        module_number=num,
                        module_name=name,
                        category=category,
                        is_enabled=True,
                        status="ready",
                        version="1.0.0",
                        description=desc,
                        last_heartbeat=datetime.now(timezone.utc),
                    )
                    db.add(mod)
                db.commit()
                app_logger.info("Successfully seeded 22 system modules.")
        except Exception as exc:
            app_logger.error("Error seeding modules into database: {}", exc)
            db.rollback()

    @staticmethod
    def get_all_modules(db: Session) -> List[ModuleStatusSchema]:
        """Returns list of all registered modules."""
        modules = db.query(ModuleStatus).order_by(ModuleStatus.module_number.asc()).all()
        return [ModuleStatusSchema.model_validate(m) for m in modules]

    @classmethod
    def get_system_overview(cls, db: Session) -> SystemOverviewSchema:
        """Generates high-level system architecture overview."""
        modules = cls.get_all_modules(db)
        total = len(modules)
        operational = sum(1 for m in modules if m.is_enabled and m.status in ("ready", "operational"))

        return SystemOverviewSchema(
            total_modules=total,
            operational_modules=operational,
            system_status="healthy" if operational == total else "degraded",
            modules=modules,
            timestamp=datetime.now(timezone.utc),
        )
