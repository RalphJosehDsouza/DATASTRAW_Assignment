import csv
import hashlib
import json
import os
from datetime import date, timedelta
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from roster.catalog_seed import write_catalog
from roster.coverage import Duty, Slot
from roster.dashboard import people_rows
from roster.drafts import decode, encode, live_inputs
from roster.models import Absence, Allocation, DateMinimum, Employee, Holiday, SavedRoster, WeekdayMinimum
from roster.month_validation import validate_month


FIRST = date(2027, 2, 1)
LAST = date(2027, 2, 28)
FIXTURE = Path(__file__).resolve().parents[2] / "demo" / "february_2027.csv"
EXPECTED = "91af1d066e0df54295acea3d19103e9f6ab010bf43e1a064821e4dd501f59233"


def read_fixture():
    entries = {date(2027, 2, number): [] for number in range(1, 29)}
    with FIXTURE.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            duty = Duty(row["employee"], Slot(row["brand"], row["process"]))
            for number in row["days"].split():
                entries[date(2027, 2, int(number))].append(duty)
    return entries


def remove_february_interval(records):
    """Cut only the demonstration month out of temporary allocations or absences."""
    overlaps = records.filter(starts__lte=LAST).filter(Q(ends__isnull=True) | Q(ends__gte=FIRST))
    for record in list(overlaps):
        before = record.starts < FIRST
        after = record.ends is None or record.ends > LAST
        if before:
            original_end = record.ends
            record.ends = FIRST - timedelta(days=1)
            record.save(update_fields=["ends"])
            if after:
                record.pk = None
                record.starts = LAST + timedelta(days=1)
                record.ends = original_end
                record.save(force_insert=True)
        elif after:
            record.starts = LAST + timedelta(days=1)
            record.save(update_fields=["starts"])
        else:
            record.delete()


class Command(BaseCommand):
    help = "Restore the assessment catalog and its exact saved February 2027 demonstration roster."

    def add_arguments(self, parser):
        parser.add_argument("--demo-id", required=True, choices=["assessment"])

    @transaction.atomic
    def handle(self, *args, **options):
        if options["demo_id"] != "assessment" or os.environ.get("ROSTER_DEMO_MODE") != "assessment":
            raise CommandError("The assessment reset requires ROSTER_DEMO_MODE=assessment and --demo-id assessment.")

        roster, _ = SavedRoster.objects.select_for_update().get_or_create(
            month=FIRST, defaults={"duties": {}, "solver_status": "REFERENCE"})
        staff, slots, canonical_allocations = write_catalog(restore=True)
        WeekdayMinimum.objects.filter(slot_id__in=slots).delete()
        DateMinimum.objects.filter(slot_id__in=slots, day__range=(FIRST, LAST)).delete()
        Holiday.objects.filter(day__range=(FIRST, LAST)).exclude(day=date(2027, 2, 9)).delete()
        remove_february_interval(Absence.objects.filter(employee_id__in=staff))
        remove_february_interval(Allocation.objects.filter(employee_id__in=staff, slot_id__in=slots)
                                 .exclude(pk__in=canonical_allocations))

        roster.duties = encode(read_fixture())
        roster.status = SavedRoster.Status.DRAFT
        roster.solver_status = "REFERENCE"
        roster.save(update_fields=["duties", "status", "solver_status"])
        roster.events.all().delete()
        roster.refresh_from_db()
        entries = decode(roster.duties)
        inputs = live_inputs(FIRST)
        report = validate_month(inputs, entries)
        if report["shortages"] or report["violations"]:
            raise CommandError(f"Reference roster failed validation: {len(report['shortages'])} gaps, "
                               f"{len(report['violations'])} duty or rest violations.")

        calendar = people_rows(inputs, entries, inputs.dates, Employee.objects.filter(pk__in=staff))
        states = sorted((row["day"].isoformat(), row["person"].name, row["status"], row["holiday"],
                         [(slot.brand, slot.process) for slot in row["slots"]]) for row in calendar)
        payload = json.dumps([roster.status, states], separators=(",", ":")).encode("ascii")
        digest = hashlib.sha256(payload).hexdigest()
        if digest != EXPECTED:
            raise CommandError("Reference roster checksum mismatch. Reset rolled back.")
        self.stdout.write(f"Restored February 2027 as a draft: {len(states)} employee-days, "
                          f"{sum(len(duties) for duties in entries.values())} duties. SHA-256 {digest}")
