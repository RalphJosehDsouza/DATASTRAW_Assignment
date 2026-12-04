from calendar import monthrange
from datetime import date, timedelta
from collections import defaultdict

from .calendar_rules import required_staff
from .coverage import Slot
from .month_data import MonthInput, week_dates
from .models import Absence, Allocation, BrandProcess, DateMinimum, Employee, Holiday, RestPolicy, WeekdayMinimum


def resolve_month(year, month, history):
    """Compile current DB rules and date-effective eligibility; caller supplies committed history."""
    days = [date(year, month, i) for i in range(1, monthrange(year, month)[1] + 1)]
    strict = RestPolicy.objects.filter(pk=1, leave_counts=False).exists()
    start = week_dates(days[0])[0] if strict else days[0]
    end = week_dates(days[-1])[-1] if strict else days[-1]
    context = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    employee_rules = list(Employee.objects.values_list("name", "fixed_off", "preferred_off"))
    employees = {name: fixed for name, fixed, _ in employee_rules}
    preferred_off = {name: preferred for name, _, preferred in employee_rules if preferred is not None}
    if set(history) != set(employees) or any(len(v) != 6 for v in history.values()):
        raise ValueError("Six opening work indicators are required per employee")
    rows = list(BrandProcess.objects.select_related("brand", "process"))
    slots = {r.pk: Slot(r.brand.name, r.process.name) for r in rows}
    holidays = set(Holiday.objects.filter(day__range=(start, end)).values_list("day", flat=True))
    recurring = defaultdict(dict)
    for pk, weekday, n in WeekdayMinimum.objects.values_list("slot_id", "weekday", "minimum"):
        recurring[pk][weekday] = n
    exceptions = defaultdict(dict)
    for pk, day, n in DateMinimum.objects.filter(day__range=(start, end)).values_list("slot_id", "day", "minimum"):
        exceptions[pk][day] = n
    eligible = {slot:set() for slot in slots.values()}
    daily_eligible = {day:{slot:set() for slot in eligible} for day in context}
    for pk, name, first, last in Allocation.objects.filter(starts__lte=end).values_list(
            "slot_id", "employee__name", "starts", "ends"):
        if last is not None and last < start:
            continue
        slot = slots[pk]
        if first <= days[-1] and (last is None or last >= days[0]):
            eligible[slot].add(name)
        for day in context:
            if first <= day and (last is None or day <= last):
                daily_eligible[day][slot].add(name)
    demand = {d:{slots[r.pk]:required_staff(d, r.calendar or r.brand.calendar, r.minimum,
                holidays, recurring[r.pk], exceptions[r.pk]) for r in rows} for d in context}
    unavailable = {d:{n for n, off in employees.items() if d.weekday() == off} for d in context}
    no_credit = defaultdict(set)
    absences = Absence.objects.filter(approved=True, starts__lte=end, ends__gte=start)
    for name, first, last, kind in absences.values_list("employee__name", "starts", "ends", "kind"):
        for day in context:
            if not first <= day <= last:
                continue
            unavailable[day].add(name)
            if strict and kind in ("leave", "comp_off") and employees[name] != day.weekday():
                allocated = [s for s, names in daily_eligible[day].items() if name in names]
                if not allocated or any(demand[day][s] for s in allocated):
                    no_credit[day].add(name)
    return MonthInput(days, set(employees), demand, eligible, unavailable, history, daily_eligible,
                      no_rest_credit=dict(no_credit), preferred_off=preferred_off)
