from datetime import date
from unittest.mock import patch
from django.core.management import call_command
from django.test import TestCase
from roster.coverage import Slot
from roster.drafts import get_or_generate, live_inputs
from roster.models import Absence, Allocation, Brand, BrandProcess, Employee, SavedRoster


class CatalogIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", demo_id="assessment", verbosity=0)

    def test_seed_twice_and_keep_edits(self):
        employee = Employee.objects.get(name="Asha")
        employee.fixed_off = 4
        employee.save()
        before = Allocation.objects.count()
        call_command("seed_demo", demo_id="assessment", verbosity=0)
        employee.refresh_from_db()
        self.assertEqual((Employee.objects.count(), Brand.objects.count(), BrandProcess.objects.count()), (32, 25, 90))
        self.assertEqual((employee.fixed_off, Allocation.objects.count()), (4, before))

    def test_dated_relief_and_approved_leave(self):
        worker = Employee.objects.get(name="Dev")
        slot = BrandProcess.objects.get(brand__name="Cedar", process__name="CS")
        Allocation.objects.filter(slot=slot, employee=worker).update(ends=date(2027, 2, 8))
        Absence.objects.create(employee=worker, starts=date(2027, 2, 8), ends=date(2027, 2, 8), approved=True, kind="leave")
        inp = live_inputs(date(2027, 2, 1))
        key = Slot("Cedar", "CS")
        self.assertIn("Dev", inp.eligible_on(date(2027, 2, 8))[key])
        self.assertIn("Dev", inp.unavailable[date(2027, 2, 8)])
        self.assertNotIn("Dev", inp.eligible_on(date(2027, 2, 9))[key])

    def test_generate_save_and_reopen_same_id(self):
        month = date(2027, 2, 1)
        draft = get_or_generate(month)
        self.assertEqual(len(draft.duties), 28)
        with patch("roster.drafts.generate_month", side_effect=AssertionError("unexpected solve")):
            self.assertEqual(get_or_generate(month).pk, draft.pk)
        self.assertEqual(SavedRoster.objects.count(), 1)
