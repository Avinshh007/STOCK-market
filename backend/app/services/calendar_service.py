"""
NSE Expiry Calendar Provider & Trading Schedule Interface.
Implements the current Tuesday expiry convention for newly created NSE contracts,
holiday shifting to previous trading days, year-boundary transitions,
and resolution against official Instrument Master records when available.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Set, Dict, Any
from datetime import datetime, date, timedelta, timezone
from sqlalchemy.orm import Session

from backend.app.core.logging import app_logger
from backend.app.models.instrument import Instrument


# Standard NSE Official Trading Holidays (India) for calendar calculations
# Dynamically extensible per calendar year
DEFAULT_NSE_TRADING_HOLIDAYS: Set[date] = {
    # 2026 Calendar
    date(2026, 1, 26),   # Republic Day (Monday)
    date(2026, 3, 3),    # Holi (Tuesday - holiday test case!)
    date(2026, 4, 3),    # Good Friday (Friday)
    date(2026, 4, 14),   # Dr. Ambedkar Jayanti (Tuesday - holiday test case!)
    date(2026, 5, 1),    # Maharashtra Day (Friday)
    date(2026, 8, 15),   # Independence Day (Saturday)
    date(2026, 10, 2),   # Mahatma Gandhi Jayanti (Friday)
    date(2026, 10, 20),  # Dussehra (Tuesday - holiday test case!)
    date(2026, 11, 10),  # Diwali Balipratipada (Tuesday - holiday test case!)
    date(2026, 12, 25),  # Christmas (Friday)
    # 2027 Calendar (Year boundary test case)
    date(2027, 1, 26),   # Republic Day (Tuesday - holiday test case!)
}


class ExpiryCalendarProvider(ABC):
    """Abstract interface for derivative expiry calendars."""

    @abstractmethod
    def is_trading_holiday(self, d: date) -> bool:
        """Returns True if date is a weekend or declared exchange holiday."""
        pass

    @abstractmethod
    def get_previous_trading_day(self, d: date) -> date:
        """Returns the preceding valid trading day when a target date is a holiday."""
        pass

    @abstractmethod
    def get_upcoming_expiries(
        self,
        underlying_key: str,
        count: int = 3,
        from_date: Optional[datetime] = None,
        db: Optional[Session] = None,
    ) -> List[datetime]:
        """Calculates upcoming derivative expiry timestamps."""
        pass


class NSEExpiryCalendarProvider(ExpiryCalendarProvider):
    """
    NSE Derivative Expiry Calendar Provider.
    Convention:
    - Weekly Expiry: Tuesday (weekday 1) for newly created NSE derivative contracts.
    - Monthly Expiry: Last Tuesday of the contract month.
    - Holiday Exception: If Tuesday is an exchange holiday, expiry shifts to previous trading day.
    - Integration: Uses official Instrument Master records as source of truth if available.
    """

    def __init__(
        self,
        weekly_expiry_weekday: int = 1,  # 1 = Tuesday
        custom_holidays: Optional[Set[date]] = None,
        settlement_hour_utc: int = 10,   # 15:30 IST = 10:00 UTC
    ):
        self.weekly_expiry_weekday = weekly_expiry_weekday
        self.holidays = set(custom_holidays) if custom_holidays else set(DEFAULT_NSE_TRADING_HOLIDAYS)
        self.settlement_hour_utc = settlement_hour_utc

    def is_trading_holiday(self, d: date) -> bool:
        """Checks if a date is a weekend (Saturday=5, Sunday=6) or an official exchange holiday."""
        if d.weekday() >= 5:
            return True
        return d in self.holidays

    def get_previous_trading_day(self, d: date) -> date:
        """Rolls backward to the previous open exchange session."""
        current = d - timedelta(days=1)
        while self.is_trading_holiday(current):
            current -= timedelta(days=1)
        return current

    def adjust_for_holiday(self, target_date: date) -> date:
        """If target date is a holiday or weekend, shifts to the previous valid trading day."""
        if self.is_trading_holiday(target_date):
            return self.get_previous_trading_day(target_date)
        return target_date

    def get_next_weekly_expiry(self, from_dt: datetime) -> datetime:
        """Calculates next upcoming weekly expiry date, applying holiday shifts."""
        current_date = from_dt.date()
        days_ahead = (self.weekly_expiry_weekday - current_date.weekday()) % 7

        # If today is Tuesday: if session already passed settlement hour, advance to next week
        if days_ahead == 0:
            if from_dt.hour >= self.settlement_hour_utc:
                days_ahead = 7

        raw_target = current_date + timedelta(days=days_ahead)
        adjusted_target = self.adjust_for_holiday(raw_target)

        # If holiday-adjusted date has already elapsed today, advance by a week
        if adjusted_target < current_date or (adjusted_target == current_date and from_dt.hour >= self.settlement_hour_utc):
            raw_target += timedelta(days=7)
            adjusted_target = self.adjust_for_holiday(raw_target)

        return datetime(
            adjusted_target.year,
            adjusted_target.month,
            adjusted_target.day,
            self.settlement_hour_utc,
            0,
            0,
            tzinfo=timezone.utc,
        )

    def get_monthly_expiry(self, year: int, month: int) -> datetime:
        """
        Calculates the monthly contract expiry for a given year and month.
        Defined as the last Tuesday of the month, adjusted to previous trading day if holiday.
        """
        # Determine the last day of the month
        if month == 12:
            next_month = date(year + 1, 1, 1)
        else:
            next_month = date(year, month + 1, 1)
        last_day = next_month - timedelta(days=1)

        # Find the last occurrence of weekly_expiry_weekday in the month
        offset = (last_day.weekday() - self.weekly_expiry_weekday) % 7
        last_tuesday = last_day - timedelta(days=offset)

        # Shift if holiday
        adjusted_expiry = self.adjust_for_holiday(last_tuesday)

        return datetime(
            adjusted_expiry.year,
            adjusted_expiry.month,
            adjusted_expiry.day,
            self.settlement_hour_utc,
            0,
            0,
            tzinfo=timezone.utc,
        )

    def get_upcoming_expiries(
        self,
        underlying_key: str,
        count: int = 3,
        from_date: Optional[datetime] = None,
        db: Optional[Session] = None,
    ) -> List[datetime]:
        """
        Retrieves upcoming expiries.
        First checks official Instrument Master records if a database session is provided.
        Falls back to algorithmic Tuesday calendar convention with holiday adjustments.
        """
        if from_date is None:
            from_date = datetime.now(timezone.utc)
        elif from_date.tzinfo is None:
            from_date = from_date.replace(tzinfo=timezone.utc)

        # 1. Source of Truth: Check official Instrument Master if available
        if db is not None:
            try:
                symbol = underlying_key.split("|")[-1]
                instruments = (
                    db.query(Instrument.expiry)
                    .filter(
                        Instrument.underlying_key == underlying_key,
                        Instrument.expiry > from_date,
                    )
                    .distinct()
                    .order_by(Instrument.expiry.asc())
                    .limit(count)
                    .all()
                )
                if instruments:
                    official_expiries = [
                        i[0].replace(tzinfo=timezone.utc) if i[0].tzinfo is None else i[0]
                        for i in instruments
                    ]
                    if len(official_expiries) >= count:
                        return official_expiries
            except Exception as e:
                app_logger.debug("Instrument master expiry query fell back to calendar provider: {}", e)

        # 2. Algorithmic Tuesday Expiry Calendar Generation
        expiries = []
        seen_dates = set()
        cursor = from_date

        while len(expiries) < count:
            exp_dt = self.get_next_weekly_expiry(cursor)
            exp_d = exp_dt.date()
            if exp_d not in seen_dates and exp_dt > from_date:
                seen_dates.add(exp_d)
                expiries.append(exp_dt)
            # Advance cursor for next calculation
            cursor = datetime(exp_d.year, exp_d.month, exp_d.day, 12, 0, tzinfo=timezone.utc) + timedelta(days=1)

        return expiries


# Global default calendar provider singleton
default_expiry_calendar = NSEExpiryCalendarProvider()


class CalendarService:
    """Convenience service for trading day & holiday checks."""
    _provider = default_expiry_calendar

    @classmethod
    def is_trading_day(cls, dt_or_date: Optional[Any] = None) -> bool:
        """Returns True if date is a weekday and not an exchange holiday."""
        if dt_or_date is None:
            target_date = datetime.now(timezone.utc).date()
        elif isinstance(dt_or_date, datetime):
            target_date = dt_or_date.date()
        elif isinstance(dt_or_date, date):
            target_date = dt_or_date
        else:
            return False
        return not cls._provider.is_trading_holiday(target_date)

    @classmethod
    def is_holiday(cls, dt_or_date: Optional[Any] = None) -> bool:
        """Returns True if date is a weekend or declared exchange holiday."""
        return not cls.is_trading_day(dt_or_date)

