from datetime import date

from .coverage import Duty, validate_day
from .month_data import MonthInput


def validate_month(inputs: MonthInput, entries: dict[date, list[Duty]], *, include_coverage=False) -> dict:
    missing, violations = [], []
    warnings = []
    coverage = []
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
            if include_coverage and counts.required:
                coverage.append(dict(day=day.isoformat(), brand=slot.brand, process=slot.process,
                                     required=counts.required, credited=counts.credited))
            if counts.missing:
                missing.append((day.isoformat(), slot.brand, slot.process, counts.missing))
        for duty, reasons in report.violations.items():
            violations.append((day.isoformat(), duty.employee, duty.slot.brand, duty.slot.process, reasons))
        working = {d.employee for d in duties}
        warnings.extend((day.isoformat(), name) for name in sorted(working) if inputs.prefers_off(name, day))
        for employee in inputs.employees:
            streaks[employee] = streaks[employee] + 1 if employee in working else 0
            if streaks[employee] > 6:
                violations.append((day.isoformat(), employee, "consecutive_work"))
    for day, working in sorted(inputs.future_work.items()):
        for employee in inputs.employees:
            streaks[employee] = streaks[employee] + 1 if employee in working else 0
            if streaks[employee] > 6:
                violations.append((day.isoformat(), employee, "consecutive_work"))
    if inputs.no_rest_credit:
        working_by_day = {day: {d.employee for d in duties} for day, duties in entries.items()}
        for employee in sorted(inputs.employees):
            for monday, rest_dates in inputs.separate_rest_weeks(employee):
                if all(employee in working_by_day[d] if d in entries else inputs.boundary_worked(d, employee)
                       for d in rest_dates):
                    violations.append((monday.isoformat(), employee, "weekly_rest"))
    result = {"shortages": missing, "violations": violations, "warnings": warnings}
    if include_coverage:
        result["coverage"] = sorted(coverage, key=lambda row: (row["day"], row["brand"], row["process"]))
    return result
