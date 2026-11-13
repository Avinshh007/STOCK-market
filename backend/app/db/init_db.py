"""
Database initialization and seeding.
Ensures directories exist, creates database schema, and seeds base metadata.
"""

from pathlib import Path
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from backend.app.core.database import engine, SessionLocal
from backend.app.db.base import Base
from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.services.system_service import SystemService
from backend.app.services.intelligence_service import IntelligenceService
from backend.app.services.instrument_service import InstrumentService
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.news.news_service import NewsService
from backend.app.services.global_market.global_market_service import GlobalMarketService
from backend.app.services.market_bias.bias_service import MarketBiasService
from backend.app.services.backtest.backtest_service import BacktestService
from backend.app.services.alerts.alert_service import AlertService
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.auth.operator_auth_service import OperatorAuthService
from backend.app.services.paper_trading.strategy_service import StrategyService
from backend.app.models.system import SystemAuditLog


def _upgrade_sqlite_schema() -> None:
    """Safely adds missing columns to existing SQLite tables when schema evolves."""
    try:
        with engine.connect() as conn:
            inspector = inspect(engine)
            if "intelligence_sources" in inspector.get_table_names():
                cols = {c["name"] for c in inspector.get_columns("intelligence_sources")}
                if "auth_required" not in cols:
                    conn.execute(text("ALTER TABLE intelligence_sources ADD COLUMN auth_required BOOLEAN DEFAULT 0 NOT NULL"))
                if "auth_type" not in cols:
                    conn.execute(text("ALTER TABLE intelligence_sources ADD COLUMN auth_type VARCHAR(50) DEFAULT 'None' NOT NULL"))
                if "license_notes" not in cols:
                    conn.execute(text("ALTER TABLE intelligence_sources ADD COLUMN license_notes TEXT"))
                if "articles_count" not in cols:
                    conn.execute(text("ALTER TABLE intelligence_sources ADD COLUMN articles_count INTEGER DEFAULT 0 NOT NULL"))
                if "health_status" not in cols:
                    conn.execute(text("ALTER TABLE intelligence_sources ADD COLUMN health_status VARCHAR(30) DEFAULT 'IDLE' NOT NULL"))
                if "operational_status" not in cols:
                    conn.execute(text("ALTER TABLE intelligence_sources ADD COLUMN operational_status VARCHAR(50) DEFAULT 'DISCONNECTED' NOT NULL"))
                conn.commit()

            if "news_articles" in inspector.get_table_names():
                art_cols = {c["name"] for c in inspector.get_columns("news_articles")}
                if "event_group_id" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN event_group_id VARCHAR(100)"))
                if "event_group_title" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN event_group_title VARCHAR(500)"))
                if "group_confidence" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN group_confidence FLOAT"))
                if "group_reasons" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN group_reasons TEXT"))
                if "importance_score" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN importance_score FLOAT DEFAULT 5.0 NOT NULL"))
                if "impact_horizon" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN impact_horizon VARCHAR(30) DEFAULT 'IMMEDIATE_INTRADAY' NOT NULL"))
                if "impact_explanation" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN impact_explanation TEXT"))
                if "sentiment_reasoning" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN sentiment_reasoning TEXT"))
                if "is_mixed_sentiment" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN is_mixed_sentiment BOOLEAN DEFAULT 0 NOT NULL"))
                if "ai_processed" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN ai_processed BOOLEAN DEFAULT 0 NOT NULL"))
                if "ai_provider" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN ai_provider VARCHAR(50)"))
                if "ai_model" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN ai_model VARCHAR(50)"))
                if "ai_processed_at" not in art_cols:
                    conn.execute(text("ALTER TABLE news_articles ADD COLUMN ai_processed_at DATETIME"))
                conn.commit()

            if "market_events" in inspector.get_table_names():
                evt_cols = {c["name"] for c in inspector.get_columns("market_events")}
                if "event_nature" not in evt_cols:
                    conn.execute(text("ALTER TABLE market_events ADD COLUMN event_nature VARCHAR(30) DEFAULT 'SCHEDULED' NOT NULL"))
                if "importance_score" not in evt_cols:
                    conn.execute(text("ALTER TABLE market_events ADD COLUMN importance_score FLOAT DEFAULT 5.0 NOT NULL"))
                if "impact_horizon" not in evt_cols:
                    conn.execute(text("ALTER TABLE market_events ADD COLUMN impact_horizon VARCHAR(30) DEFAULT 'SHORT_TERM_DAYS' NOT NULL"))
                if "confidence" not in evt_cols:
                    conn.execute(text("ALTER TABLE market_events ADD COLUMN confidence FLOAT DEFAULT 0.8 NOT NULL"))
                if "explanation" not in evt_cols:
                    conn.execute(text("ALTER TABLE market_events ADD COLUMN explanation TEXT"))
                conn.commit()

            if "market_bias_snapshots" in inspector.get_table_names():
                bias_cols = {c["name"] for c in inspector.get_columns("market_bias_snapshots")}
                if "data_provenance" not in bias_cols:
                    conn.execute(text("ALTER TABLE market_bias_snapshots ADD COLUMN data_provenance VARCHAR(32) DEFAULT 'SIMULATED' NOT NULL"))
                conn.commit()

            if "backtest_runs" in inspector.get_table_names():
                run_cols = {c["name"] for c in inspector.get_columns("backtest_runs")}
                if "market_segment" not in run_cols:
                    conn.execute(text("ALTER TABLE backtest_runs ADD COLUMN market_segment VARCHAR(32) DEFAULT 'NSE_EQUITY_INTRADAY' NOT NULL"))
                conn.commit()

            if "backtest_trades" in inspector.get_table_names():
                trade_cols = {c["name"] for c in inspector.get_columns("backtest_trades")}
                if "is_ambiguous_bar" not in trade_cols:
                    conn.execute(text("ALTER TABLE backtest_trades ADD COLUMN is_ambiguous_bar BOOLEAN DEFAULT 0 NOT NULL"))
                if "is_gap_exit" not in trade_cols:
                    conn.execute(text("ALTER TABLE backtest_trades ADD COLUMN is_gap_exit BOOLEAN DEFAULT 0 NOT NULL"))
                conn.commit()

            if "simulated_orders" in inspector.get_table_names():
                order_cols = {c["name"] for c in inspector.get_columns("simulated_orders")}
                if "expired_at" not in order_cols:
                    conn.execute(text("ALTER TABLE simulated_orders ADD COLUMN expired_at DATETIME"))
                conn.commit()

            if "simulated_positions" in inspector.get_table_names():
                pos_cols = {c["name"] for c in inspector.get_columns("simulated_positions")}
                if "safety_status" not in pos_cols:
                    conn.execute(text("ALTER TABLE simulated_positions ADD COLUMN safety_status VARCHAR(30) DEFAULT 'NORMAL' NOT NULL"))
                if "mtm_status" not in pos_cols:
                    conn.execute(text("ALTER TABLE simulated_positions ADD COLUMN mtm_status VARCHAR(30) DEFAULT 'VALID' NOT NULL"))
                if "last_valid_market_price" not in pos_cols:
                    conn.execute(text("ALTER TABLE simulated_positions ADD COLUMN last_valid_market_price FLOAT"))
                if "last_valid_price_timestamp" not in pos_cols:
                    conn.execute(text("ALTER TABLE simulated_positions ADD COLUMN last_valid_price_timestamp DATETIME"))
                conn.commit()

            if "instruments" in inspector.get_table_names():
                inst_cols = {c["name"] for c in inspector.get_columns("instruments")}
                if "freeze_quantity" in inst_cols:
                    conn.execute(text("UPDATE instruments SET freeze_quantity = 1800 WHERE freeze_quantity IS NULL AND tradingsymbol LIKE '%NIFTY%' AND tradingsymbol NOT LIKE '%BANK%'"))
                    conn.execute(text("UPDATE instruments SET freeze_quantity = 900 WHERE freeze_quantity IS NULL AND tradingsymbol LIKE '%BANKNIFTY%'"))
                    conn.commit()
    except Exception as e:
        app_logger.warning("SQLite schema column upgrade skipped/handled: {}", e)


def init_database() -> None:
    """Initializes tables and seeds initial state."""
    app_logger.info("Initializing database at: {}", settings.DATABASE_URL)

    # Ensure data and logs directories exist
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Path(settings.LOG_DIR).mkdir(parents=True, exist_ok=True)

    # Create all defined tables
    Base.metadata.create_all(bind=engine)
    app_logger.info("Database schema tables created successfully.")

    # Upgrade schema columns if table already existed in SQLite
    _upgrade_sqlite_schema()

    # Seed modules, source registry, baseline instruments, historical sample candles, and news fixtures
    db: Session = SessionLocal()
    try:
        SystemService.seed_modules_if_empty(db)
        IntelligenceService.seed_sources_if_empty(db)
        InstrumentService.seed_baseline_if_empty(db)
        HistoricalDataService.seed_sample_history_if_empty(db)
        NewsService.seed_sample_news_if_empty(db)
        GlobalMarketService.seed_global_market_if_empty(db)
        MarketBiasService.seed_bias_if_empty(db)
        BacktestService.seed_backtest_if_empty(db)
        AlertService.seed_alerts_if_empty(db)
        RiskService.seed_risk_if_empty(db)
        OperatorAuthService.seed_default_operator(db)
        StrategyService.seed_strategies_if_empty(db)

        # Log startup audit event
        audit = SystemAuditLog(
            event_type="SYSTEM_INITIALIZE",
            source="backend.app.db.init_db",
            message=f"Market Analyzer DB initialized in {settings.ENVIRONMENT} mode.",
            level="INFO",
        )
        db.add(audit)
        db.commit()
    except Exception as exc:
        app_logger.error("Error during database seeding: {}", exc)
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
