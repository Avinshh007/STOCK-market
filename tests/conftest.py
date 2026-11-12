"""
Pytest configuration and test fixtures.
Sets up isolated test database, dependency overrides, and FastAPI TestClient.
"""

import pytest
from typing import Generator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from backend.app.core.database import Base, get_db
from backend.app.main import app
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

# Test SQLite in-memory database URL
TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


@pytest.fixture(scope="session")
def setup_test_db():
    """Initializes tables in test database once per session."""
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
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
    db.close()
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def db_session(setup_test_db) -> Generator[Session, None, None]:
    """Yields a database session with transaction rollback after each test."""
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provides a TestClient with database session overridden."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
