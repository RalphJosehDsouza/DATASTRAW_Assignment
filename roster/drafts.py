from datetime import date, timedelta
from .catalog import resolve_month
from .coverage import Duty, Slot
from .models import Employee, SavedRoster
from .month_solver import generate_month
from .month_validation import validate_month


def encode(entries):
    return {day.isoformat(): [[d.employee, d.slot.brand, d.slot.process] for d in sorted(duties)]
            for day, duties in entries.items()}


def decode(rows):
    return {date.fromisoformat(day): [Duty(person, Slot(brand, process)) for person, brand, process in duties]
            for day, duties in rows.items()}


def live_inputs(month):
    boundary = [(month - timedelta(days=i)).isoformat() for i in range(6, 0, -1)]
    previous = SavedRoster.objects.filter(month=(month - timedelta(days=1)).replace(day=1)).first()
    worked = {day: {row[0] for row in previous.duties[day]} if previous else set() for day in boundary}
    people = Employee.objects.values_list("name", flat=True)
    history = {p: tuple(p in worked[day] for day in boundary) for p in people}
    inputs = resolve_month(month.year, month.month, history)
    inputs.future_work = following_work(inputs.dates[-1])
    return inputs


def following_work(last_day):
    following = SavedRoster.objects.filter(month=last_day + timedelta(days=1)).first()
    if following is None:
        return {}
    return {day: {d.employee for d in duties} for day, duties in decode(following.duties).items()
            if day <= last_day + timedelta(days=6)}


def get_or_generate(month):
    existing = SavedRoster.objects.filter(month=month).first()
    if existing:
        return existing
    inputs = live_inputs(month)
    if not inputs.employees or not inputs.eligible:
        raise ValueError("Add employees and brand processes or seed the demo first.")
    candidate = generate_month(inputs)
    if candidate.entries is None:
        raise ValueError(f"Solver returned {candidate.status}. No draft was saved.")
    report = validate_month(inputs, candidate.entries)
    if report["violations"]:
        raise ValueError("The candidate failed independent validation. No draft was saved.")
    roster, _ = SavedRoster.objects.get_or_create(month=month, defaults={
        "duties": encode(candidate.entries), "solver_status": candidate.status})
    return roster
