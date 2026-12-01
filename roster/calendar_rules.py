"""Resolve one process's staffing requirement for a local calendar date."""
from datetime import date


def required_staff(day: date, calendar: str, minimum: int, holidays: set[date],
                   weekday_minima: dict[int, int], exceptions: dict[date, int]) -> int:
    if day in exceptions:
        return exceptions[day]
    if calendar not in {"daily", "holiday_off", "sunday_holiday_off"}:
        raise ValueError(f"Unknown operating calendar: {calendar}")
    if day in holidays and calendar != "daily":
        return 0
    if day.weekday() == 6 and calendar == "sunday_holiday_off":
        return 0
    return weekday_minima.get(day.weekday(), minimum)
