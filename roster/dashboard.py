"""Read-only projections of a saved month and its current staffing rules."""
from collections import defaultdict

from .coverage import Slot
from .drafts import following_work
from .models import Absence, Brand, Employee, Holiday, Pod, Process
from .repairs import day_report, rest_blocked


VIEWS = ("company", "pod", "brand", "process", "employee")
ENTITIES = {"pod": Pod, "brand": Brand, "process": Process, "employee": Employee}


def selection(view, raw):
    if view not in VIEWS:
        raise ValueError("Choose a supported roster view.")
    model = ENTITIES.get(view)
    options = list(model.objects.order_by("name").values_list("pk", "name")) if model else []
    if raw:
        try:
            selected = int(raw)
        except ValueError:
            raise ValueError("Choose an entity from the list.") from None
        if selected not in dict(options):
            raise ValueError("The selected entity does not exist in this view.")
    elif view == "employee" and options:
        selected = options[0][0]
    else:
        selected = None
    return options, selected


def people_rows(inputs, entries, days, people):
    """Return employee-day rows; every absence and holiday is loaded once."""
    people = list(people)
    absences = defaultdict(list)
    for event in Absence.objects.filter(employee_id__in=[p.pk for p in people], approved=True,
                                        starts__lte=days[-1], ends__gte=days[0]).order_by("kind", "pk"):
        for day in days:
            if event.starts <= day <= event.ends:
                absences[event.employee_id, day].append(event.get_kind_display())
    holidays = dict(Holiday.objects.filter(day__range=(days[0], days[-1])).values_list("day", "name"))
    future = following_work(inputs.dates[-1])
    rows = []
    for day in days:
        report = day_report(inputs, entries, day)
        credited = set().union(*report.credited_workers.values())
        duties = defaultdict(list)
        for duty in entries[day]:
            duties[duty.employee].append(duty.slot)
        for person in people:
            assigned = sorted(duties[person.name])
            labels = absences[person.pk, day].copy()
            if person.fixed_off == day.weekday():
                labels.append("Fixed off")
            if not labels and assigned:
                labels.append("Working" if person.name in credited else "Assignment conflict")
            if not labels:
                eligible = inputs.eligible_on(day)
                allocated = [slot for slot, names in eligible.items() if person.name in names]
                if allocated and not any(inputs.demand[day][slot] for slot in allocated):
                    labels.append("Holiday" if day in holidays else "Closed")
                elif rest_blocked(inputs, entries, day, person.name, future):
                    labels.append("Weekly rest")
                else:
                    labels.append("Available / unassigned")
            rows.append({"day": day, "person": person, "status": " · ".join(labels), "slots": assigned,
                         "credited": person.name in credited, "holiday": holidays.get(day, "")})
    return rows


def projection(inputs, entries, view, selected, day, slots):
    people = Employee.objects.select_related("pod", "pod__lead").order_by("pod__name", "name")
    if view == "employee":
        return {"employee_days": people_rows(inputs, entries, inputs.dates, people.filter(pk=selected))}
    if view in ("company", "pod"):
        if selected:
            people = people.filter(pod_id=selected)
        rows = people_rows(inputs, entries, [day], people)
        return {"people_rows": rows, "headcount": sum(row["credited"] for row in rows)}

    report = day_report(inputs, entries, day)
    if view == "brand":
        ordered = slots.order_by("brand__name", "process__name")
        if selected:
            ordered = ordered.filter(brand_id=selected)
    else:
        ordered = slots.order_by("process__name", "brand__name")
        if selected:
            ordered = ordered.filter(process_id=selected)
    rows = []
    for pk, brand, process in ordered.values_list("pk", "brand__name", "process__name"):
        slot = Slot(brand, process)
        counts = report.coverage[slot]
        rows.append({"slot": slot, "id": pk, "required": counts.required, "credited": counts.credited,
                     "missing": counts.missing, "names": sorted(report.credited_workers.get(slot, ()))})
    return {"coverage_rows": rows}
