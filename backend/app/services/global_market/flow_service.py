"""
Institutional Flow Service (FII & DII Cash Market Analytics).
Calculates multi-day cumulative flows (5-day, 10-day, 20-day), trend directions,
flow divergence, and institutional absorption dynamics.
"""

from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime, date, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend.app.models.global_market import InstitutionalFlow
from backend.app.schemas.global_market import (
    InstitutionalFlowSchema,
    FlowsListResponse,
    FlowSummaryResponse,
)
from backend.app.core.logging import app_logger


class FlowService:
    """Computes FII/DII net flows, multi-day cumulative metrics, and institutional divergence."""

    @classmethod
    def get_latest_flow(cls, db: Session) -> Optional[InstitutionalFlowSchema]:
        """Returns the most recent official or test institutional cash market flow record."""
        flow = db.query(InstitutionalFlow).order_by(desc(InstitutionalFlow.trading_date)).first()
        return InstitutionalFlowSchema.model_validate(flow) if flow else None

    @classmethod
    def get_flow_history(
        cls,
        db: Session,
        page: int = 1,
        page_size: int = 20,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        market_segment: Optional[str] = "CASH",
    ) -> FlowsListResponse:
        """Retrieves paginated historical daily institutional flow records."""
        query = db.query(InstitutionalFlow)
        if market_segment and market_segment != "ALL":
            query = query.filter(InstitutionalFlow.market_segment == market_segment.upper())
        if start_date:
            query = query.filter(InstitutionalFlow.trading_date >= start_date)
        if end_date:
            query = query.filter(InstitutionalFlow.trading_date <= end_date)

        total = query.count()
        records = (
            query.order_by(desc(InstitutionalFlow.trading_date))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return FlowsListResponse(
            total_records=total,
            page=page,
            page_size=page_size,
            flows=[InstitutionalFlowSchema.model_validate(r) for r in records],
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_flow_summary(cls, db: Session, market_segment: str = "CASH") -> FlowSummaryResponse:
        """
        Calculates 5-day, 10-day, and 20-day cumulative net flows,
        trend directions, and flow divergence between foreign and domestic institutions.
        """
        # Fetch the most recent 20 trading sessions ordered chronologically ascending
        recent_flows = (
            db.query(InstitutionalFlow)
            .filter(InstitutionalFlow.market_segment == market_segment.upper())
            .order_by(desc(InstitutionalFlow.trading_date))
            .limit(20)
            .all()
        )

        now = datetime.now(timezone.utc)
        if not recent_flows:
            return FlowSummaryResponse(
                latest_trading_date=None,
                latest_fii_net=0.0,
                latest_dii_net=0.0,
                latest_combined_net=0.0,
                cum_5d_fii_net=0.0,
                cum_5d_dii_net=0.0,
                cum_5d_combined_net=0.0,
                cum_10d_fii_net=0.0,
                cum_10d_dii_net=0.0,
                cum_10d_combined_net=0.0,
                cum_20d_fii_net=0.0,
                cum_20d_dii_net=0.0,
                cum_20d_combined_net=0.0,
                fii_trend="NEUTRAL",
                dii_trend="NEUTRAL",
                flow_divergence="INSUFFICIENT_DATA: No historical flow records found in database",
                market_segment=market_segment,
                is_simulated=False,
                timestamp=now,
            )

        latest = recent_flows[0]
        has_simulated = any(f.is_simulated for f in recent_flows)

        # 5-day cumulative sum
        f5 = recent_flows[:5]
        cum_5d_fii = round(sum(f.fii_net_value for f in f5), 2)
        cum_5d_dii = round(sum(f.dii_net_value for f in f5), 2)
        cum_5d_comb = round(cum_5d_fii + cum_5d_dii, 2)

        # 10-day cumulative sum
        f10 = recent_flows[:10]
        cum_10d_fii = round(sum(f.fii_net_value for f in f10), 2)
        cum_10d_dii = round(sum(f.dii_net_value for f in f10), 2)
        cum_10d_comb = round(cum_10d_fii + cum_10d_dii, 2)

        # 20-day cumulative sum
        cum_20d_fii = round(sum(f.fii_net_value for f in recent_flows), 2)
        cum_20d_dii = round(sum(f.dii_net_value for f in recent_flows), 2)
        cum_20d_comb = round(cum_20d_fii + cum_20d_dii, 2)

        # Determine FII trend (based on 5-day flow magnitude)
        if cum_5d_fii >= 5000.0:
            fii_trend = "HEAVY_BUYING"
        elif cum_5d_fii >= 1000.0:
            fii_trend = "MODERATE_BUYING"
        elif cum_5d_fii <= -5000.0:
            fii_trend = "HEAVY_SELLING"
        elif cum_5d_fii <= -1000.0:
            fii_trend = "MODERATE_SELLING"
        else:
            fii_trend = "NEUTRAL"

        # Determine DII trend (based on 5-day flow magnitude)
        if cum_5d_dii >= 5000.0:
            dii_trend = "HEAVY_BUYING"
        elif cum_5d_dii >= 1000.0:
            dii_trend = "MODERATE_BUYING"
        elif cum_5d_dii <= -5000.0:
            dii_trend = "HEAVY_SELLING"
        elif cum_5d_dii <= -1000.0:
            dii_trend = "MODERATE_SELLING"
        else:
            dii_trend = "NEUTRAL"

        # Determine Institutional Flow Divergence
        divergence = cls.classify_divergence(fii_trend=fii_trend, dii_trend=dii_trend)

        return FlowSummaryResponse(
            latest_trading_date=latest.trading_date,
            latest_fii_net=latest.fii_net_value,
            latest_dii_net=latest.dii_net_value,
            latest_combined_net=latest.combined_net_value,
            cum_5d_fii_net=cum_5d_fii,
            cum_5d_dii_net=cum_5d_dii,
            cum_5d_combined_net=cum_5d_comb,
            cum_10d_fii_net=cum_10d_fii,
            cum_10d_dii_net=cum_10d_dii,
            cum_10d_combined_net=cum_10d_comb,
            cum_20d_fii_net=cum_20d_fii,
            cum_20d_dii_net=cum_20d_dii,
            cum_20d_combined_net=cum_20d_comb,
            fii_trend=fii_trend,
            dii_trend=dii_trend,
            flow_divergence=divergence,
            market_segment=market_segment,
            is_simulated=has_simulated,
            timestamp=now,
        )

    @classmethod
    def classify_divergence(
        cls,
        fii_trend: Optional[str] = None,
        dii_trend: Optional[str] = None,
        fii_5d: Optional[float] = None,
        dii_5d: Optional[float] = None,
    ) -> str:
        """Categorizes institutional flow dynamic based on trends or 5-day cumulative totals."""
        if fii_5d is not None and dii_5d is not None:
            if fii_5d < 0 and dii_5d > 0:
                return "DIVERGENT: FII persistent selling absorbed by Domestic Institutional (DII) cash support"
            elif fii_5d > 0 and dii_5d > 0:
                return "CONCURRENT_INFLOW: Mutual institutional buying across foreign and domestic funds"
            elif fii_5d < 0 and dii_5d < 0:
                return "CONCURRENT_OUTFLOW: Dual institutional selling pressure"
            else:
                return "DIVERGENT: Domestic institutional profit booking against foreign accumulation"

        fii_t = fii_trend or "NEUTRAL"
        dii_t = dii_trend or "NEUTRAL"
        if "SELLING" in fii_t and "BUYING" in dii_t:
            return "DIVERGENT: FII persistent selling absorbed by Domestic Institutional (DII) cash support"
        elif "BUYING" in fii_t and "BUYING" in dii_t:
            return "CONVERGENT BULLISH: Mutual institutional inflows from foreign and domestic funds"
        elif "SELLING" in fii_t and "SELLING" in dii_t:
            return "CONVERGENT BEARISH: Dual institutional outflows exerting systemic market pressure"
        elif "BUYING" in fii_t and "SELLING" in dii_t:
            return "DIVERGENT: FII foreign accumulation offset by domestic institutional profit booking"
        else:
            return "NEUTRAL / BALANCED: Institutional flow activity within normal rangebound thresholds"

    _classify_divergence = classify_divergence
