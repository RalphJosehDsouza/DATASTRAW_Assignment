from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from roster.drafts import encode
from roster.coverage import Duty, Slot
from roster.models import Absence, BrandProcess, Employee, SavedRoster


class RepairViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", demo_id="assessment", verbosity=0)
        cls.manager = User.objects.create_user("manager")
        cls.manager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="roster", codename__in=["change_savedroster", "view_savedroster"]))
        cls.viewer = User.objects.create_user("viewer")
        cls.viewer.user_permissions.add(Permission.objects.get(codename="view_savedroster"))
        rows = {date(2027, 2, i): [] for i in range(1, 29)}
        cls.day = date(2027, 2, 1)
        rows[cls.day] = [Duty("Asha", Slot("Cedar", "CS"))]
        cls.draft = SavedRoster.objects.create(month=cls.day, duties=encode(rows), solver_status="FEASIBLE")
        cls.absent("Asha")
        cls.slot = BrandProcess.objects.get(brand__name="Cedar", process__name="CS")

    @classmethod
    def absent(cls, person):
        Absence.objects.create(employee=Employee.objects.get(name=person), starts=cls.day,
                              ends=cls.day, kind="leave", approved=True)

    def setUp(self):
        self.client.force_login(self.manager)
        self.preview_url = reverse("preview-edit", args=[self.draft.pk])
        self.save_url = reverse("save-edit", args=[self.draft.pk])
        self.params = dict(day=self.day.isoformat(), brand="Cedar", process="CS",
                           employee="Dev", action="cover", scope="slot")

    def test_gap_link_preview_save_and_replay(self):
        gap = reverse("gap-candidates", args=[self.draft.pk, self.slot.pk]) + "?day=2027-02-01"
        self.assertContains(self.client.get("/?month=2027-02"), gap)
        self.assertContains(self.client.get(gap), "Dev")
        old = self.draft.duties.copy()
        with patch("roster.drafts.generate_month", side_effect=AssertionError("unexpected generation")):
            response = self.client.post(self.preview_url, self.params)
            self.assertContains(response, "Remove Asha from CS")
            self.draft.refresh_from_db()
            self.assertEqual(old, self.draft.duties)
            token = {"preview": response.context["token"]}
            self.assertEqual(self.client.post(self.save_url, token).status_code, 302)
            self.assertEqual(self.client.post(self.save_url, token).status_code, 409)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.duties, {**old, self.day.isoformat(): [["Dev", "Cedar", "CS"]]})
        self.assertEqual(self.client.get(gap).status_code, 400)

    def test_new_absence_invalidates_preview_without_writing(self):
        token = self.client.post(self.preview_url, self.params).context["token"]
        old = self.draft.duties.copy()
        self.absent("Dev")
        self.assertEqual(self.client.post(self.save_url, {"preview": token}).status_code, 409)
        self.draft.refresh_from_db()
        self.assertEqual(self.draft.duties, old)

    def test_permissions_csrf_and_signed_confirmation(self):
        self.assertEqual(self.client.post(self.save_url, {"preview": "forged"}).status_code, 400)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.manager)
        self.assertEqual(strict.post(self.preview_url, self.params).status_code, 403)
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post(self.preview_url, self.params).status_code, 403)
        self.assertEqual(self.client.post(self.save_url, {}).status_code, 403)
