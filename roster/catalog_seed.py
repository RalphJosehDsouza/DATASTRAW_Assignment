"""Reference data with stable natural keys. Regular ownership is distinct from relief."""

from datetime import date

def seed_records():
    owners = ["Asha"] + [f"Owner{i:02d}" for i in range(2, 21)]
    crews = {"Harbor": ["Ira", "Jo"], "Vale": ["Jo", "Kai"], "Kite": ["Ben", "Cy", "Dev"],
             "Birch": ["Lea", "Max", "Nia"], "Elm": ["Oli", "Pia", "Ray"]}
    employees = owners + sorted(set().union(*crews.values()))
    pods = ["North", "South", "East", "West"]
    staff = [(name, pods[i % 4], 2 if i == 1 else 6 if i < 20 else None)
             for i, name in enumerate(employees)]
    rules, allocations, brands = [], [], []
    for i, owner in enumerate(owners):
        brand = "Cedar" if i == 0 else f"Brand{i+1:02d}"
        continuous = i < 2
        brands.append((brand, "daily" if continuous else "sunday_holiday_off"))
        for process in ("CS", "ACC", "NDR", "Retention"):
            override = {"ACC":"sunday_holiday_off", "NDR":"holiday_off"}.get(process, "") if continuous else ""
            rules.append((brand, process, override, 1))
            allocations.append((owner, brand, process, "regular"))
            if continuous:
                allocations.append(("Dev" if i == 0 else "Nia", brand, process, "relief"))
    for brand, crew in crews.items():
        brands.append((brand, "holiday_off" if brand == "Kite" else "sunday_holiday_off"))
        for process, workers in (("CS", crew), ("ACC", [crew[0], crew[-1]])):
            rules.append((brand, process, "", 2 if (brand, process) == ("Kite", "CS") else 1))
            allocations.extend((employee, brand, process, "regular") for employee in workers)
    return pods, staff, brands, rules, allocations


def write_catalog(*, restore=False):
    from .models import Allocation, Brand, BrandProcess, Employee, Holiday, Pod, Process

    def write(model, **fields):
        method = model.objects.update_or_create if restore else model.objects.get_or_create
        return method(**fields)[0]

    pod_names, people, brands, rules, allocations = seed_records()
    pods = {name: Pod.objects.get_or_create(name=name)[0] for name in pod_names}
    staff = {}
    leads = {}
    for name, pod, off in people:
        staff[name] = write(Employee, name=name, defaults={
            "pod": pods[pod], "fixed_off": off, "preferred_off": 6 if name == "Dev" else None,
        })
        leads.setdefault(pod, staff[name])
    for name, pod in pods.items():
        if restore or not pod.lead_id:
            pod.lead = leads[name] if restore else Employee.objects.filter(pod=pod).order_by("pk").first()
            pod.save(update_fields=["lead"])
    accounts = {name: write(Brand, name=name, defaults={"calendar": calendar}) for name, calendar in brands}
    slots = {}
    for brand, name, override, minimum in rules:
        process = Process.objects.get_or_create(name=name)[0]
        slots[brand, name] = write(BrandProcess, brand=accounts[brand], process=process,
                                   defaults={"calendar": override, "minimum": minimum})
    allocation_ids = set()
    for person, brand, process, role in allocations:
        record = write(Allocation, employee=staff[person], slot=slots[brand, process],
                       starts=date(2027, 1, 1), defaults={"role": role, "ends": None})
        allocation_ids.add(record.pk)
    write(Holiday, day=date(2027, 2, 9), defaults={"name": "Demo holiday"})
    return [p.pk for p in staff.values()], [s.pk for s in slots.values()], allocation_ids
