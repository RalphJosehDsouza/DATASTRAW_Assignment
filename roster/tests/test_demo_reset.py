import os
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse

from roster.models import Absence, Allocation, BrandProcess, DateMinimum, Employee, Holiday, SavedRoster, WeekdayMinimum


@patch.dict(os.environ, {"ROSTER_DEMO_MODE": "assessment"})
class DemoResetTests(TestCase):
    month = date(2027, 2, 1)

    def reset(self):
        output = StringIO()
        call_command("reset_demo", demo_id="assessment", stdout=output)
        return output.getvalue()

    def test_two_resets_restore_walkthrough_and_preserve_other_records(self):
        with patch("roster.month_solver.generate_month", side_effect=AssertionError("unexpected solve")), patch(
                "roster.drafts.generate_month", side_effect=AssertionError("unexpected solve")):
            first = self.reset()
            roster = SavedRoster.objects.get(month=self.month)
            original = roster.duties
            monday = original["2027-02-08"]
            self.assertEqual({p for p, b, _ in monday if b == "Cedar"}, {"Asha"})
            self.assertEqual({p for p, b, s in monday if (b, s) == ("Kite", "CS")}, {"Ben", "Cy"})
            self.assertFalse(any(p == "Dev" for p, _, _ in monday))
            account = User.objects.create_user("reviewer", is_staff=True)
            account.groups.create(name="Reviewers")
            roster.events.create(actor=account, state="published")
            roster.status = "published"
            roster.duties = {}
            roster.save()
            another = SavedRoster.objects.create(month=date(2028, 1, 1), duties={}, solver_status="UNKNOWN")
            owner = Employee.objects.get(name="Asha")
            owner.fixed_off = 3
            owner.save()
            slot = BrandProcess.objects.get(brand__name="Cedar", process__name="CS")
            Allocation.objects.filter(slot=slot, employee=owner).delete()
            WeekdayMinimum.objects.create(slot=slot, weekday=0, minimum=3)
            DateMinimum.objects.create(slot=slot, day=self.month, minimum=4)
            later = DateMinimum.objects.create(slot=slot, day=date(2028, 1, 1), minimum=3)
            Absence.objects.create(employee=owner, starts=date(2027, 1, 30), ends=date(2027, 3, 2),
                                   approved=True, kind="leave")
            self.assertEqual(self.reset(), first)
            self.assertEqual(self.reset(), first)
            roster.refresh_from_db()
            self.assertEqual((roster.status, roster.duties), ("draft", original))
            self.assertFalse(roster.events.exists())
            self.assertTrue(SavedRoster.objects.filter(pk=another.pk).exists())
            self.assertTrue(DateMinimum.objects.filter(pk=later.pk).exists())
            self.assertEqual(set(Absence.objects.values_list("starts", "ends")), {
                (date(2027, 1, 30), date(2027, 1, 31)), (date(2027, 3, 1), date(2027, 3, 2))})
            self.assertTrue(account.groups.filter(name="Reviewers").exists())

    def test_restored_roster_supports_the_manager_walkthrough(self):
        self.reset()
        roster = SavedRoster.objects.get(month=self.month)
        manager = User.objects.create_user("manager", is_staff=True)
        manager.user_permissions.add(*Permission.objects.filter(content_type__app_label="roster",
            codename__in=("view_savedroster", "change_savedroster")))
        self.client.force_login(manager)
        day = date(2027, 2, 8)
        Absence.objects.create(employee=Employee.objects.get(name="Asha"), starts=day, ends=day,
                               kind="leave", approved=True)
        slot = BrandProcess.objects.get(brand__name="Cedar", process__name="CS")
        result = self.client.get(reverse("gap-candidates", args=(roster.pk, slot.pk)), {"day": day.isoformat()})
        self.assertContains(result, "Dev")
        result = self.client.post(reverse("preview-edit", args=(roster.pk,)), {
            "day": day.isoformat(), "brand": "Cedar", "process": "CS", "employee": "Dev",
            "action": "cover", "scope": "brand"})
        self.assertEqual(self.client.post(reverse("save-edit", args=(roster.pk,)),
                                         {"preview": result.context["token"]}).status_code, 302)
        validation = self.client.post(reverse("validate-roster", args=(roster.pk,)))
        self.assertEqual(validation.context["gaps"], [])
        self.assertEqual(validation.context["report"]["violations"], [])
        roster.refresh_from_db()
        rows = roster.duties[day.isoformat()]
        self.assertEqual([p for p, b, _ in rows if b == "Cedar"], ["Dev"] * 4)
        self.assertEqual({p for p, b, s in rows if (b, s) == ("Kite", "CS")}, {"Ben", "Cy"})
        self.assertEqual(self.client.post("/ops/reset_demo/").status_code, 404)

    def test_guard_rejects_wrong_mode_and_id_without_writes(self):
        with patch.dict(os.environ, {"ROSTER_DEMO_MODE": ""}), self.assertRaises(CommandError):
            self.reset()
        with self.assertRaises(CommandError):
            call_command("reset_demo", demo_id="other")
        self.assertFalse(Employee.objects.exists())
        self.assertFalse(SavedRoster.objects.exists())

    def test_legal_equal_count_swap_fails_checksum_and_rolls_back(self):
        from roster.management.commands import reset_demo
        self.reset()
        roster = SavedRoster.objects.get(month=self.month)
        roster.status = "published"
        roster.save()
        Holiday.objects.create(day=self.month, name="Reviewed closure")
        entries = reset_demo.read_fixture()
        duty = next(d for d in entries[self.month] if d.employee == "Asha" and d.slot.process == "CS")
        entries[self.month].remove(duty)
        entries[self.month].append(type(duty)("Dev", duty.slot))
        with patch.object(reset_demo, "read_fixture", return_value=entries), self.assertRaisesRegex(CommandError, "checksum"):
            self.reset()
        roster.refresh_from_db()
        self.assertEqual(roster.status, "published")
        self.assertTrue(Holiday.objects.filter(day=self.month, name="Reviewed closure").exists())
