from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .coverage import Duty
from .month_data import MonthInput


@dataclass
class MonthCandidate:
    status: str
    solver_seconds: float
    entries: dict[date, list[Duty]] | None


def generate_month(inputs: MonthInput, budget_seconds: float = 12) -> MonthCandidate:
    """Minimize shortages subject to availability, weekly rest and rolling work limits."""
    from ortools.sat.python import cp_model

    model = cp_model.CpModel()
    choices = {}
    work = defaultdict(list)
    missing = []
    worked_preferred_off = []
    for day in inputs.dates:
        by_employee_brand = defaultdict(list)
        for slot, required in inputs.demand[day].items():
            if required < 0:
                raise ValueError("Minimum staffing must be nonnegative")
            if required == 0:
                continue
            selected = []
            for employee in sorted(inputs.eligible_on(day)[slot] - inputs.unavailable[day]):
                choice = model.new_bool_var(f"d{len(choices)}")
                choices[day, Duty(employee, slot)] = choice
                by_employee_brand[employee, slot.brand].append(choice)
                selected.append(choice)
            short = model.new_int_var(0, required, f"s{len(missing)}")
            model.add(sum(selected) + short == required)
            missing.append(short)
        by_employee = defaultdict(list)
        for (employee, brand), duties in by_employee_brand.items():
            on_brand = model.new_bool_var(f"b_{employee}_{brand}_{day.day}")
            model.add_max_equality(on_brand, duties)
            by_employee[employee].append(on_brand)
        for employee in sorted(inputs.employees):
            worked = model.new_bool_var(f"w_{employee}_{day.day}")
            model.add(sum(by_employee[employee]) == worked)
            work[employee].append(worked)
            if inputs.prefers_off(employee, day) and by_employee[employee]:
                worked_preferred_off.append(worked)
    for employee, flags in work.items():
        if len(inputs.history[employee]) != 6:
            raise ValueError("Supply six committed history days for every worker")
        sequence = [int(v) for v in inputs.history[employee]] + flags
        sequence.extend(int(employee in inputs.future_work[day]) for day in sorted(inputs.future_work))
        for start in range(len(sequence) - 6):
            model.add(sum(sequence[start:start + 7]) <= 6)
        by_date = dict(zip(inputs.dates, flags))
        for _, rest_dates in inputs.separate_rest_weeks(employee):
            worked = [by_date[d] if d in by_date else int(inputs.boundary_worked(d, employee))
                      for d in rest_dates]
            model.add(sum(worked) <= len(worked) - 1)
    # One uncovered position costs more than every possible preference conflict combined.
    coverage_weight = len(worked_preferred_off) + 1
    model.minimize(coverage_weight * sum(missing) + sum(worked_preferred_off))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = budget_seconds
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    label = solver.status_name(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return MonthCandidate(label, solver.wall_time, None)
    entries = {day: [] for day in inputs.dates}
    for (day, duty), flag in choices.items():
        if solver.value(flag):
            entries[day].append(duty)
    return MonthCandidate(label, solver.wall_time, entries)
