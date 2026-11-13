"""
Master Base import module for SQLAlchemy and Alembic migrations.
Imports all models so metadata discovers them for table creation.
"""

from backend.app.core.database import Base
from backend.app.models.system import SystemAuditLog, ModuleStatus
from backend.app.models.intelligence import IntelligenceSource
from backend.app.models.upstox import UpstoxToken
from backend.app.models.instrument import Instrument, InstrumentSyncMeta
from backend.app.models.market_data import MarketCandle, DataQualityLog, MarketFeedState
from backend.app.models.market_structure import MarketStructureLevel, DetectedCandlePattern
from backend.app.models.options import (
    OptionContract,
    OptionChainSnapshot,
    OptionOIHistory,
    OptionGreek,
    OptionsAnalyticsSnapshot,
)
from backend.app.models.news import NewsArticle, MarketEvent, SourceSyncLog
from backend.app.models.global_market import (
    GlobalMarketInstrument,
    GlobalMarketSnapshot,
    InstitutionalFlow,
    GlobalCueSnapshot,
    GlobalDataSyncLog,
)
from backend.app.models.market_bias import MarketBiasSnapshot, BiasEngineConfig
from backend.app.models.backtest import (
    BacktestDatasetMetadata,
    BacktestStrategy,
    BacktestRun,
    BacktestTrade,
    BacktestMetrics,
    PredictionEvaluation,
)
from backend.app.models.alerts import (
    AlertRule,
    AlertEvent,
    AlertLifecycleLog,
    NotificationDeliveryLog,
    SchedulerProcessLock,
)
from backend.app.models.risk import (
    RiskProfile,
    RiskAssessment,
    RiskLimitUsage,
    SafetyControlState,
    KillSwitchEvent,
)
from backend.app.models.operator import OperatorUser, OperatorSession
from backend.app.models.operations import (
    DailyMarketReport,
    TradingJournalEntry,
    SchedulerJobExecutionLog,
)
from backend.app.models.paper_trading import (
    Strategy,
    StrategyVersion,
    StrategySignal,
    SimulatedOrder,
    SimulatedOrderEvent,
    SimulatedFill,
    SimulatedPosition,
    SimulatedTrade,
    PortfolioSnapshot,
    StrategyPerformanceSnapshot,
)

__all__ = [
    "Base",
    "SystemAuditLog",
    "ModuleStatus",
    "IntelligenceSource",
    "UpstoxToken",
    "Instrument",
    "InstrumentSyncMeta",
    "MarketCandle",
    "DataQualityLog",
    "MarketFeedState",
    "MarketStructureLevel",
    "DetectedCandlePattern",
    "OptionContract",
    "OptionChainSnapshot",
    "OptionOIHistory",
    "OptionGreek",
    "OptionsAnalyticsSnapshot",
    "NewsArticle",
    "MarketEvent",
    "SourceSyncLog",
    "GlobalMarketInstrument",
    "GlobalMarketSnapshot",
    "InstitutionalFlow",
    "GlobalCueSnapshot",
    "GlobalDataSyncLog",
    "MarketBiasSnapshot",
    "BiasEngineConfig",
    "BacktestDatasetMetadata",
    "BacktestStrategy",
    "BacktestRun",
    "BacktestTrade",
    "BacktestMetrics",
    "PredictionEvaluation",
    "AlertRule",
    "AlertEvent",
    "AlertLifecycleLog",
    "NotificationDeliveryLog",
    "SchedulerProcessLock",
    "RiskProfile",
    "RiskAssessment",
    "RiskLimitUsage",
    "SafetyControlState",
    "KillSwitchEvent",
    "OperatorUser",
    "OperatorSession",
    "DailyMarketReport",
    "TradingJournalEntry",
    "SchedulerJobExecutionLog",
    "Strategy",
    "StrategyVersion",
    "StrategySignal",
    "SimulatedOrder",
    "SimulatedOrderEvent",
    "SimulatedFill",
    "SimulatedPosition",
    "SimulatedTrade",
    "PortfolioSnapshot",
    "StrategyPerformanceSnapshot",
]
