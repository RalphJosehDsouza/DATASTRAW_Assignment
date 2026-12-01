from calendar import monthrange
from datetime import date
from collections import defaultdict

from .calendar_rules import required_staff
from .coverage import Slot
from .month_data import MonthInput
from .models import Absence, Allocation, BrandProcess, DateMinimum, Employee, Holiday, WeekdayMinimum


def resolve_month(year, month, history):
    """Compile current DB rules and date-effective eligibility; caller supplies committed history."""
    days = [date(year, month, i) for i in range(1, monthrange(year, month)[1] + 1)]
    employees = dict(Employee.objects.values_list("name", "fixed_off"))
    if set(history) != set(employees) or any(len(v) != 6 for v in history.values()):
        raise ValueError("Six opening work indicators are required per employee")
    rows = list(BrandProcess.objects.select_related("brand", "process"))
    slots = {r.pk: Slot(r.brand.name, r.process.name) for r in rows}
    holidays = set(Holiday.objects.filter(day__range=(days[0], days[-1])).values_list("day", flat=True))
    recurring = defaultdict(dict)
    for pk, weekday, n in WeekdayMinimum.objects.values_list("slot_id", "weekday", "minimum"):
        recurring[pk][weekday] = n
    exceptions = defaultdict(dict)
    for pk, day, n in DateMinimum.objects.filter(day__range=(days[0], days[-1])).values_list("slot_id", "day", "minimum"):
        exceptions[pk][day] = n
    eligible = {slot:set() for slot in slots.values()}
    daily_eligible = {day:{slot:set() for slot in eligible} for day in days}
    for pk, name, first, last in Allocation.objects.filter(starts__lte=days[-1]).values_list(
            "slot_id", "employee__name", "starts", "ends"):
        if last is not None and last < days[0]:
            continue
        slot = slots[pk]
        eligible[slot].add(name)
        for day in days:
            if first <= day and (last is None or day <= last):
                daily_eligible[day][slot].add(name)
    unavailable = {d:{n for n, off in employees.items() if d.weekday() == off} for d in days}
    for name, first, last in Absence.objects.filter(approved=True, starts__lte=days[-1],
            ends__gte=days[0]).values_list("employee__name", "starts", "ends"):
        for day in days:
            if first <= day <= last:
                unavailable[day].add(name)
    demand = {d:{slots[r.pk]:required_staff(d, r.calendar or r.brand.calendar, r.minimum,
                holidays, recurring[r.pk], exceptions[r.pk]) for r in rows} for d in days}
    return MonthInput(days, set(employees), demand, eligible, unavailable, history, daily_eligible)
