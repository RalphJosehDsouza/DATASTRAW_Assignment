from datetime import date
from django.core.management.base import BaseCommand
from django.db import transaction
from roster.catalog_seed import seed_records
from roster.models import Allocation, Brand, BrandProcess, Employee, Holiday, Pod, Process


class Command(BaseCommand):
    help = "Add the fictional assessment catalog. Existing records keep their current values."

    def add_arguments(self, parser):
        parser.add_argument("--demo-id", required=True, choices=["assessment"])

    @transaction.atomic
    def handle(self, *args, **options):
        pod_names, people, brands, rules, allocations = seed_records()
        pods = {n: Pod.objects.get_or_create(name=n)[0] for n in pod_names}
        staff = {}
        for name, pod, off in people:
            staff[name], _ = Employee.objects.get_or_create(name=name, defaults={"pod": pods[pod], "fixed_off": off})
        for pod in pods.values():
            if not pod.lead_id:
                pod.lead = Employee.objects.filter(pod=pod).order_by("pk").first()
                pod.save(update_fields=["lead"])
        brands_by_name = {n: Brand.objects.get_or_create(name=n, defaults={"calendar": cal})[0] for n, cal in brands}
        slots = {}
        for brand, name, override, minimum in rules:
            process, _ = Process.objects.get_or_create(name=name)
            slots[brand, name], _ = BrandProcess.objects.get_or_create(
                brand=brands_by_name[brand], process=process,
                defaults={"calendar":override, "minimum":minimum})
        for employee, brand, name, role in allocations:
            Allocation.objects.get_or_create(employee=staff[employee], slot=slots[brand, name],
                starts=date(2027, 1, 1), defaults={"role":role})
        Holiday.objects.get_or_create(day=date(2027, 2, 9), defaults={"name":"Demo holiday"})
        self.stdout.write(f"Seed complete: {len(staff)} employees, {len(brands)} brands, {len(slots)} processes across brands.")
