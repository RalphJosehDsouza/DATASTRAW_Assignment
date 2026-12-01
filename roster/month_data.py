"""Resolved scheduling inputs for generation and validation; synthetic probe fixture."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from .coverage import Slot

DAY = timedelta(days=1)


@dataclass
class MonthInput:
    dates: list[date]
    employees: set[str]
    demand: dict[date, dict[Slot, int]]
    eligible: dict[Slot, set[str]]
    unavailable: dict[date, set[str]]
    # Committed days immediately before the month, oldest first.
    history: dict[str, tuple[bool, ...]]
    daily_eligible: dict[date, dict[Slot, set[str]]] | None = None

    def eligible_on(self, day: date) -> dict[Slot, set[str]]:
        return self.eligible if self.daily_eligible is None else self.daily_eligible[day]


def benchmark_month(year: int, month: int) -> MonthInput:
    days = [date(year, month, i) for i in range(1, monthrange(year, month)[1] + 1)]
    owners = ["Asha"] + [f"Owner{i:02d}" for i in range(2, 21)]
    crews = [
        ["Ira", "Jo"], ["Jo", "Kai"], ["Ben", "Cy", "Dev"],
        ["Lea", "Max", "Nia"], ["Oli", "Pia", "Ray"],
    ]
    employees = set(owners).union(*crews)
    eligible = {}
    for i, owner in enumerate(owners):
        brand = "Cedar" if i == 0 else f"Brand{i+1:02d}"
        for process in ("CS", "ACC", "NDR", "Retention"):
            relief = {"Dev"} if i == 0 else {"Nia"} if i == 1 else set()
            eligible[Slot(brand, process)] = {owner} | relief
    shared = dict(zip(("Harbor", "Vale", "Kite", "Birch", "Elm"), crews))
    for brand, crew in shared.items():
        eligible[Slot(brand, "CS")] = set(crew)
        eligible[Slot(brand, "ACC")] = {crew[0], crew[-1]}
    demand, unavailable = {}, {}
    for day in days:
        sunday = day.weekday() == 6
        holiday = day.day == 9  # Fictional, in each probe month.
        daily = {}
        for slot in eligible:
            if slot.brand in shared:
                active = not sunday and not holiday
                minimum = 2 if slot == Slot("Kite", "CS") else 1
            elif slot.brand in {"Cedar", "Brand02"}:
                active = (slot.process != "ACC" or not (sunday or holiday)) and (
                    slot.process != "NDR" or not holiday
                )
                minimum = 1
            else:
                active = not (sunday or holiday)
                minimum = 1
            daily[slot] = minimum if active else 0
        demand[day] = daily
        unavailable[day] = set(owners[2:] + ["Asha"]) if sunday else set()
        if day.weekday() == 2:
            unavailable[day].add(owners[1])
    # Fixture boundary assumption: all staff rested immediately before this month.
    history = {employee: (False,) * 6 for employee in employees}
    return MonthInput(days, employees, demand, eligible, unavailable, history)
