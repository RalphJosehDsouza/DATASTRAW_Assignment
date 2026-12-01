"""Coverage on one date, after calendar and qualification rules have been resolved."""

from collections import Counter, defaultdict
from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class Slot:
    brand: str
    process: str


@dataclass(frozen=True, order=True)
class Duty:
    employee: str
    slot: Slot


@dataclass(frozen=True)
class Coverage:
    required: int
    credited: int

    @property
    def missing(self) -> int:
        return max(0, self.required - self.credited)


@dataclass
class Validation:
    coverage: dict[Slot, Coverage]
    violations: dict[Duty, list[str]]
    credited_workers: dict[Slot, set[str]]


def validate_day(demand: dict[Slot, int], eligible: dict[Slot, set[str]],
                 unavailable: set[str], duties: list[Duty]) -> Validation:
    if any(required < 0 for required in demand.values()):
        raise ValueError("Minimum staffing must be nonnegative")
    brands = defaultdict(set)
    for duty in duties:
        brands[duty.employee].add(duty.slot.brand)
    credited = defaultdict(set)
    violations = {}
    for duty, copies in Counter(duties).items():
        reasons = []
        if demand.get(duty.slot, 0) == 0:
            reasons.append("closed_or_unknown")
        if duty.employee not in eligible.get(duty.slot, set()):
            reasons.append("unqualified")
        if duty.employee in unavailable:
            reasons.append("unavailable")
        if len(brands[duty.employee]) > 1:
            reasons.append("cross_brand")
        if not reasons:
            credited[duty.slot].add(duty.employee)
        if copies > 1:
            reasons.append("duplicate")
        if reasons:
            violations[duty] = reasons
    counts = {slot: Coverage(n, len(credited[slot])) for slot, n in demand.items()}
    return Validation(counts, violations, dict(credited))
