"""Reference data with stable natural keys. Regular ownership is distinct from relief."""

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
