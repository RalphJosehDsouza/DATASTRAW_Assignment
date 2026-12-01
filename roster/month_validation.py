from datetime import date

from .coverage import Duty, validate_day
from .month_data import MonthInput


def validate_month(inputs: MonthInput, entries: dict[date, list[Duty]]) -> dict:
    missing, violations = [], []
    if set(entries) != set(inputs.dates):
        raise ValueError("A monthly candidate must contain every date, including closed dates")
    streaks = {}
    for employee, history in inputs.history.items():
        consecutive = 0
        for worked in history:
            consecutive = consecutive + 1 if worked else 0
        streaks[employee] = consecutive
    for day in inputs.dates:
        duties = entries[day]
        report = validate_day(inputs.demand[day], inputs.eligible_on(day), inputs.unavailable[day], duties)
        for slot, counts in report.coverage.items():
            if counts.missing:
                missing.append((day.isoformat(), slot.brand, slot.process, counts.missing))
        for duty, reasons in report.violations.items():
            violations.append((day.isoformat(), duty.employee, duty.slot.brand, duty.slot.process, reasons))
        working = {d.employee for d in duties}
        for employee in inputs.employees:
            streaks[employee] = streaks[employee] + 1 if employee in working else 0
            if streaks[employee] > 6:
                violations.append((day.isoformat(), employee, "consecutive_work"))
    return {"shortages": missing, "violations": violations}
