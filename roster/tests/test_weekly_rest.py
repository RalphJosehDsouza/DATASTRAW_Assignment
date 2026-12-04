from datetime import date, timedelta

from django.test import TestCase

from roster.coverage import Duty, Slot
from roster.drafts import live_inputs
from roster.models import Absence, Allocation, Brand, BrandProcess, DateMinimum, Employee, Pod, Process, RestPolicy, SavedRoster
from roster.month_solver import generate_month
from roster.month_validation import validate_month
from roster.repairs import candidates


class WeeklyRestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.month = date(2027, 2, 1)
        cls.person = Employee.objects.create(name="Asha", pod=Pod.objects.create(name="North"))
        cls.slot = BrandProcess.objects.create(brand=Brand.objects.create(name="Cedar"),
                                              process=Process.objects.create(name="CS"))
        cls.key = Slot("Cedar", "CS")
        cls.duty = Duty("Asha", cls.key)
        Allocation.objects.create(employee=cls.person, slot=cls.slot, starts=date(2027, 1, 1), role="regular")
        cls.leave = Absence.objects.create(employee=cls.person, starts=cls.month, ends=date(2027, 2, 5),
                                           kind="leave", approved=True)

    def weekend(self):
        inputs = live_inputs(self.month)
        entries = {day: [self.duty] if day.day in (6, 7) else [] for day in inputs.dates}
        return inputs, entries

    def strict(self):
        RestPolicy.objects.update_or_create(pk=1, defaults={"leave_counts": False})

    def test_weekend_work_and_repair_follow_current_policy(self):
        for strict in (False, True):
            if strict:
                self.strict()
            inputs, entries = self.weekend()
            report = validate_month(inputs, entries)
            self.assertEqual(bool(report["violations"]), strict)
            sunday = date(2027, 2, 7)
            entries[sunday] = []
            options, reasons = candidates(inputs, entries, sunday, self.key)
            self.assertEqual(bool(options), not strict)
            if strict:
                self.assertIn("weekly rest", " ".join(reasons))

    def test_comp_off_closure_fixed_off_and_full_absence(self):
        self.strict()
        self.leave.kind = "comp_off"
        self.leave.save()
        inputs, entries = self.weekend()
        self.assertTrue(validate_month(inputs, entries)["violations"])
        override = DateMinimum.objects.create(slot=self.slot, day=self.month, minimum=0)
        inputs, entries = self.weekend()
        self.assertFalse(validate_month(inputs, entries)["violations"])
        override.delete()
        self.person.fixed_off = 0
        self.person.save()
        inputs, entries = self.weekend()
        self.assertFalse(validate_month(inputs, entries)["violations"])
        self.person.fixed_off = None
        self.person.save()
        self.leave.ends = date(2027, 2, 7)
        self.leave.save()
        inputs, entries = self.weekend()
        self.assertFalse(validate_month(inputs, {day: [] for day in entries})["violations"])

    def test_boundary_week_reads_previous_month_and_future_work(self):
        self.strict()
        # April starts Thursday. Leave on March 29-31 earns no separate rest.
        month = date(2027, 4, 1)
        Absence.objects.create(employee=self.person, kind="leave", approved=True,
                               starts=date(2027, 3, 29), ends=date(2027, 3, 31))
        rows = {f"2027-05-{i:02d}": [["Asha", "Cedar", "CS"]] if i <= 6 else [] for i in range(1, 32)}
        SavedRoster.objects.create(month=date(2027, 5, 1), solver_status="REFERENCE", duties=rows)
        inputs = live_inputs(month)
        entries = {d: [self.duty] if d.day <= 4 or d.day == 30 else [] for d in inputs.dates}
        violations = validate_month(inputs, entries)["violations"]
        self.assertTrue(any(v[-1] == "weekly_rest" for v in violations))
        self.assertIn(("2027-05-06", "Asha", "consecutive_work"), violations)
        entries[month] = []
        entries[date(2027, 4, 30)] = []
        self.assertFalse(validate_month(inputs, entries)["violations"])

    def test_solver_places_separate_rest_only_when_required(self):
        for strict in (False, True):
            if strict:
                self.strict()
            inputs, _ = self.weekend()
            inputs.dates = inputs.dates[:7]
            candidate = generate_month(inputs)
            self.assertIsNotNone(candidate.entries, candidate.status)
            report = validate_month(inputs, candidate.entries)
            self.assertFalse(report["violations"])
            weekend = [self.month + timedelta(days=n) for n in (5, 6)]
            self.assertEqual(sum(bool(candidate.entries[d]) for d in weekend), 1 if strict else 2)
