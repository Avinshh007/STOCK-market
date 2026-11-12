"""
Unit tests for NSE Expiry Calendar Provider.
Tests Tuesday weekly expiry convention, holiday rollbacks to previous trading day,
monthly expiry calculations, year-boundary handling, and Instrument Master integration.
"""

import pytest
from datetime import datetime, date, timezone
from sqlalchemy.orm import Session

from backend.app.services.calendar_service import (
    NSEExpiryCalendarProvider,
    DEFAULT_NSE_TRADING_HOLIDAYS,
    default_expiry_calendar,
)
from backend.app.models.instrument import Instrument


def test_tuesday_expiry_weekday_default():
    """Confirms default weekly expiry weekday is Tuesday (1)."""
    cal = NSEExpiryCalendarProvider()
    assert cal.weekly_expiry_weekday == 1


def test_is_trading_holiday_weekend():
    """Confirms Saturdays and Sundays are identified as non-trading days."""
    cal = NSEExpiryCalendarProvider()
    # 2026-03-07 is Saturday, 2026-03-08 is Sunday
    assert cal.is_trading_holiday(date(2026, 3, 7)) is True
    assert cal.is_trading_holiday(date(2026, 3, 8)) is True
    # 2026-03-09 is Monday (non-holiday)
    assert cal.is_trading_holiday(date(2026, 3, 9)) is False


def test_holiday_shifting_holi_tuesday():
    """
    Holi on Tuesday 2026-03-03 is a declared exchange holiday.
    Target Tuesday expiry must roll back to preceding trading day: Monday 2026-03-02.
    """
    cal = NSEExpiryCalendarProvider()
    holiday_tuesday = date(2026, 3, 3)
    assert cal.is_trading_holiday(holiday_tuesday) is True

    adjusted = cal.adjust_for_holiday(holiday_tuesday)
    assert adjusted == date(2026, 3, 2)  # Monday
    assert adjusted.weekday() == 0  # Monday


def test_holiday_shifting_diwali_tuesday():
    """
    Diwali Balipratipada on Tuesday 2026-11-10 is a declared holiday.
    Target Tuesday expiry must roll back to Monday 2026-11-09.
    """
    cal = NSEExpiryCalendarProvider()
    holiday_tuesday = date(2026, 11, 10)
    assert cal.is_trading_holiday(holiday_tuesday) is True

    adjusted = cal.adjust_for_holiday(holiday_tuesday)
    assert adjusted == date(2026, 11, 9)  # Monday


def test_holiday_shifting_dussehra_tuesday():
    """
    Dussehra on Tuesday 2026-10-20 is a declared holiday.
    Target Tuesday expiry must roll back to Monday 2026-10-19.
    """
    cal = NSEExpiryCalendarProvider()
    holiday_tuesday = date(2026, 10, 20)
    assert cal.is_trading_holiday(holiday_tuesday) is True

    adjusted = cal.adjust_for_holiday(holiday_tuesday)
    assert adjusted == date(2026, 10, 19)


def test_holiday_multi_day_rollback():
    """
    If Monday before Tuesday is also a holiday, it must roll back to Friday.
    """
    custom_holidays = {
        date(2026, 5, 5),  # Tuesday
        date(2026, 5, 4),  # Monday
    }
    cal = NSEExpiryCalendarProvider(custom_holidays=custom_holidays)
    adjusted = cal.adjust_for_holiday(date(2026, 5, 5))
    # Sunday May 3 is weekend, Saturday May 2 is weekend -> rolls to Friday May 1
    assert adjusted == date(2026, 5, 1)
    assert adjusted.weekday() == 4  # Friday


def test_next_weekly_expiry_from_different_days():
    """
    Verifies that from various days of the week, the calendar targets the upcoming Tuesday.
    """
    cal = NSEExpiryCalendarProvider()

    # From Wednesday 2026-03-11 -> next Tuesday is 2026-03-17
    from_wed = datetime(2026, 3, 11, 8, 0, tzinfo=timezone.utc)
    next_exp = cal.get_next_weekly_expiry(from_wed)
    assert next_exp.date() == date(2026, 3, 17)
    assert next_exp.hour == 10  # 15:30 IST

    # From Friday 2026-03-13 -> next Tuesday is 2026-03-17
    from_fri = datetime(2026, 3, 13, 16, 0, tzinfo=timezone.utc)
    next_exp = cal.get_next_weekly_expiry(from_fri)
    assert next_exp.date() == date(2026, 3, 17)

    # From Tuesday morning 2026-03-17 at 08:00 UTC (before 10:00 UTC settlement) -> same day
    from_tue_am = datetime(2026, 3, 17, 8, 0, tzinfo=timezone.utc)
    next_exp = cal.get_next_weekly_expiry(from_tue_am)
    assert next_exp.date() == date(2026, 3, 17)

    # From Tuesday evening 2026-03-17 at 11:00 UTC (after settlement) -> next Tuesday 2026-03-24
    from_tue_pm = datetime(2026, 3, 17, 11, 0, tzinfo=timezone.utc)
    next_exp = cal.get_next_weekly_expiry(from_tue_pm)
    assert next_exp.date() == date(2026, 3, 24)


def test_monthly_expiry_calculation():
    """
    Monthly expiry is defined as the last Tuesday of the month, adjusted if holiday.
    """
    cal = NSEExpiryCalendarProvider()

    # March 2026: Tuesdays are Mar 3, Mar 10, Mar 17, Mar 24, Mar 31
    # Last Tuesday is Mar 31 (non-holiday)
    mar_exp = cal.get_monthly_expiry(2026, 3)
    assert mar_exp.date() == date(2026, 3, 31)

    # April 2026: Tuesdays are Apr 7, Apr 14, Apr 21, Apr 28
    # Last Tuesday is Apr 28
    apr_exp = cal.get_monthly_expiry(2026, 4)
    assert apr_exp.date() == date(2026, 4, 28)

    # Custom monthly test: if last Tuesday is holiday, shifts to Monday
    cal_holiday = NSEExpiryCalendarProvider(custom_holidays={date(2026, 3, 31)})
    shifted_exp = cal_holiday.get_monthly_expiry(2026, 3)
    assert shifted_exp.date() == date(2026, 3, 30)  # Monday


def test_year_boundary_expiry_transition():
    """
    Tests seamless transition from late December 2026 into January 2027.
    Republic Day 2027-01-26 is Tuesday and a holiday -> shifts to Monday 2027-01-25.
    """
    cal = NSEExpiryCalendarProvider()

    # Starting from 2026-12-28 (Monday)
    from_late_dec = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)
    expiries = cal.get_upcoming_expiries("NSE_INDEX|Nifty 50", count=5, from_date=from_late_dec)

    assert len(expiries) == 5
    # Exp 1: Dec 29, 2026 (Tuesday)
    assert expiries[0].date() == date(2026, 12, 29)
    # Exp 2: Jan 05, 2027 (Tuesday)
    assert expiries[1].date() == date(2027, 1, 5)
    # Exp 3: Jan 12, 2027 (Tuesday)
    assert expiries[2].date() == date(2027, 1, 12)
    # Exp 4: Jan 19, 2027 (Tuesday)
    assert expiries[3].date() == date(2027, 1, 19)
    # Exp 5: Jan 26 is Republic Day (Tuesday) -> shifts to Monday Jan 25!
    assert expiries[4].date() == date(2027, 1, 25)
    assert expiries[4].weekday() == 0  # Monday


def test_instrument_master_fallback_when_empty(db_session: Session):
    """
    When no matching instruments exist in Instrument table, calendar provider
    generates algorithmic Tuesday expiries seamlessly.
    """
    cal = NSEExpiryCalendarProvider()
    from_dt = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
    expiries = cal.get_upcoming_expiries(
        underlying_key="NSE_INDEX|NonExistentKey",
        count=3,
        from_date=from_dt,
        db=db_session,
    )

    assert len(expiries) == 3
    # June 1 2026 is Monday -> June 2 is Tuesday
    assert expiries[0].date() == date(2026, 6, 2)
    assert expiries[1].date() == date(2026, 6, 9)
    assert expiries[2].date() == date(2026, 6, 16)


def test_instrument_master_source_of_truth_when_populated(db_session: Session):
    """
    When official Instrument master records exist with valid expiries,
    the calendar provider uses them as the authoritative source of truth.
    """
    underlying = "NSE_INDEX|CustomNiftyTest"
    now_dt = datetime(2026, 7, 1, 10, 0, tzinfo=timezone.utc)
    exp1 = datetime(2026, 7, 7, 10, 0, tzinfo=timezone.utc)
    exp2 = datetime(2026, 7, 14, 10, 0, tzinfo=timezone.utc)
    exp3 = datetime(2026, 7, 21, 10, 0, tzinfo=timezone.utc)

    # Insert mock instruments with official expiries
    for i, exp in enumerate([exp1, exp2, exp3]):
        inst = Instrument(
            instrument_key=f"NSE_FO|NIFTY26JUL{exp.day}CE",
            exchange="NSE",
            segment="NSE_FO",
            tradingsymbol=f"NIFTY26JUL{exp.day}CE",
            name="NIFTY",
            instrument_type="OPTIDX",
            asset_type="OPTION",
            strike=24000.0,
            lot_size=25,
            tick_size=0.05,
            expiry=exp,
            underlying_key=underlying,
            underlying_symbol="NIFTY",
        )
        db_session.add(inst)
    db_session.commit()

    cal = NSEExpiryCalendarProvider()
    retrieved = cal.get_upcoming_expiries(
        underlying_key=underlying,
        count=3,
        from_date=now_dt,
        db=db_session,
    )

    assert len(retrieved) == 3
    assert retrieved[0].date() == exp1.date()
    assert retrieved[1].date() == exp2.date()
    assert retrieved[2].date() == exp3.date()
