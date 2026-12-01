"""Small-fixture CP-SAT model. Month-level rest decisions belong to C3."""

from dataclasses import dataclass

from ortools.sat.python import cp_model

from .coverage import Duty, Slot


@dataclass
class Candidate:
    status: str
    duties: list[Duty]


def generate_day(demand: dict[Slot, int], eligible: dict[Slot, set[str]],
                 unavailable: set[str]) -> Candidate:
    if any(n < 0 for n in demand.values()):
        raise ValueError("Minimum staffing must be nonnegative")
    model = cp_model.CpModel()
    choices = {}
    brand_flags = {}
    flags_by_employee = {}
    shortages = []
    for slot, required in sorted(demand.items()):
        selected = []
        for employee in sorted(eligible.get(slot, set()) - unavailable):
            key = (employee, slot.brand)
            if key not in brand_flags:
                flag = model.new_bool_var(f"brand_{len(brand_flags)}")
                brand_flags[key] = flag
                flags_by_employee.setdefault(employee, []).append(flag)
            duty = Duty(employee, slot)
            choice = model.new_bool_var(f"duty_{len(choices)}")
            choices[duty] = choice
            model.add(choice <= brand_flags[key])
            selected.append(choice)
        short = model.new_int_var(0, required, f"short_{len(shortages)}")
        model.add(sum(selected) + short == required)
        shortages.append(short)
    for flags in flags_by_employee.values():
        model.add(sum(flags) <= 1)
    model.minimize(sum(shortages))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"No usable candidate: {solver.status_name(status)}")
    return Candidate(solver.status_name(status),
                     [duty for duty, choice in choices.items() if solver.value(choice)])
