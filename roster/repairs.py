"""Inspect and preview a change to duties on one date, using live scheduling inputs."""
from dataclasses import dataclass
from datetime import timedelta

from .coverage import Duty, Slot, validate_day


@dataclass
class Candidate:
    employee: str
    current: list[str]
    processes: list[str]
    prefers_off: bool


@dataclass
class ProcessCount:
    slot: Slot
    required: int
    before: int
    after: int


@dataclass
class Change:
    duties: list[Duty]
    added: list[Duty]
    removed: list[Duty]
    counts: list[ProcessCount]
    prefers_off: bool


def day_report(inputs, entries, day):
    if day not in inputs.demand:
        raise ValueError("Choose a date inside this roster.")
    return validate_day(inputs.demand[day], inputs.eligible_on(day), inputs.unavailable[day], entries[day])


def rest_conflict(inputs, entries, day, person, future=None):
    first = inputs.dates[0]
    if future is None:
        future = inputs.future_work

    def worked(check):
        if check < first:
            return inputs.history[person][(check - first).days]
        if check in entries:
            return any(d.employee == person for d in entries[check])
        return person in future.get(check, ())

    consecutive = 1
    for direction in (-1, 1):
        for offset in range(1, 7):
            if not worked(day + timedelta(days=offset * direction)):
                break
            consecutive += 1
    if consecutive > 6:
        return "would exceed six consecutive workdays"
    if inputs.no_rest_credit:
        for _, rest_dates in inputs.separate_rest_weeks(person):
            if day in rest_dates and all(d == day or worked(d) for d in rest_dates):
                return "would lose their weekly rest"
    return ""


def candidates(inputs, entries, day, slot, future=None):
    report = day_report(inputs, entries, day)
    counts = report.coverage.get(slot)
    if not counts or not counts.required:
        raise ValueError("This process is closed or unknown on the selected date.")
    if not counts.missing:
        raise ValueError("This process is already covered.")
    eligible = inputs.eligible_on(day)
    choices, excluded = [], []
    for person in sorted(eligible.get(slot, ())):
        current = {d.slot for d in entries[day] if d.employee == person}
        if person in inputs.unavailable[day]:
            reason = "unavailable on this date"
        elif any(s.brand != slot.brand for s in current):
            reason = "assigned to another brand"
        elif slot in current:
            reason = "already assigned to this process"
        elif conflict := rest_conflict(inputs, entries, day, person, future):
            reason = conflict
        else:
            processes = sorted(s.process for s, c in report.coverage.items()
                               if c.missing and s.brand == slot.brand and s not in current
                               and person in eligible.get(s, ()))
            choices.append(Candidate(person, sorted(s.process for s in current), processes,
                                     inputs.prefers_off(person, day)))
            continue
        excluded.append(f"{person} is {reason}" if not reason.startswith("would") else f"{person} {reason}")
    if not eligible.get(slot):
        excluded.append("No worker has an active allocation for this process.")
    return choices, excluded


def preview(inputs, entries, day, slot, employee, action, scope, future=None):
    before = day_report(inputs, entries, day)
    original = entries[day]
    added, removed = [], []
    target = Duty(employee, slot)
    if action == "remove" and scope == "slot":
        if target not in original:
            raise ValueError("That assignment is no longer present.")
        removed = [target]
    elif action == "cover" and scope in ("slot", "brand"):
        choices, excluded = candidates(inputs, entries, day, slot, future)
        choice = next((c for c in choices if c.employee == employee), None)
        if not choice:
            raise ValueError(next((r for r in excluded if r.startswith(employee + " ")),
                                  "This worker has no eligible allocation for the gap."))
        processes = choice.processes if scope == "brand" else [slot.process]
        for process in processes:
            selected = Slot(slot.brand, process)
            added.append(Duty(employee, selected))
            # Replace one unavailable worker for each unit of relief. Leave all
            # other assignments intact, including unrelated unresolved issues.
            absent = sorted(d for d in original if d.slot == selected
                            and "unavailable" in before.violations.get(d, ()))
            if absent:
                removed.append(absent[0])
    else:
        raise ValueError("Choose a valid edit and scope.")
    updated = original.copy()
    for duty in removed:
        updated.remove(duty)
    updated.extend(added)
    after = validate_day(inputs.demand[day], inputs.eligible_on(day), inputs.unavailable[day], updated)
    if any(d in after.violations for d in added):
        raise ValueError("The proposed assignment violates a scheduling rule.")
    relevant = {s for s, c in before.coverage.items() if s.brand == slot.brand and c.required}
    relevant.update(d.slot for d in removed + added)
    def credit(report, s):
        return report.coverage[s].credited if s in report.coverage else 0
    counts = [ProcessCount(s, inputs.demand[day].get(s, 0), credit(before, s), credit(after, s))
              for s in sorted(relevant)]
    return Change(sorted(updated), added, removed, counts, bool(added) and inputs.prefers_off(employee, day))
