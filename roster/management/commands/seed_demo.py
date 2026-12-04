from django.core.management.base import BaseCommand
from django.db import transaction

from roster.catalog_seed import write_catalog


class Command(BaseCommand):
    help = "Add the fictional assessment catalog. Existing records keep their current values."

    def add_arguments(self, parser):
        parser.add_argument("--demo-id", required=True, choices=["assessment"])

    @transaction.atomic
    def handle(self, *args, **options):
        staff, slots, _ = write_catalog()
        self.stdout.write(f"Seed complete: {len(staff)} employees and {len(slots)} brand/process pairs.")
