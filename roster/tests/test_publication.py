from datetime import date

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from roster.models import Allocation, Brand, BrandProcess, DateMinimum, Employee, Pod, Process, SavedRoster


class PublicationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user("manager")
        cls.manager.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="roster", codename__in=("view_savedroster", "change_savedroster")))
        cls.viewer = User.objects.create_user("viewer")
        cls.viewer.user_permissions.add(Permission.objects.get(codename="view_savedroster"))
        cls.day = date(2027, 2, 1)
        cls.slot = BrandProcess.objects.create(brand=Brand.objects.create(name="Cedar"),
                                              process=Process.objects.create(name="CS"), minimum=0)
        cls.roster = SavedRoster.objects.create(month=cls.day, solver_status="FEASIBLE",
                                              duties={f"2027-02-{i:02d}": [] for i in range(1, 29)})

    def setUp(self):
        self.client.force_login(self.manager)

    def post(self, name, **fields):
        return self.client.post(reverse(name, args=[self.roster.pk]), fields)

    def review(self):
        response = self.post("validate-roster")
        self.assertEqual(response.status_code, 200)
        return response.context["review"]

    def gap(self):
        return DateMinimum.objects.create(slot=self.slot, day=self.day, minimum=1)

    def test_preferred_off_warning_once_for_two_processes_allows_clean_publication(self):
        worker = Employee.objects.create(name="Asha", pod=Pod.objects.create(name="North"), preferred_off=0)
        extra = BrandProcess.objects.create(brand=self.slot.brand, process=Process.objects.create(name="ACC"), minimum=0)
        for slot in (self.slot, extra):
            DateMinimum.objects.create(slot=slot, day=self.day, minimum=1)
            Allocation.objects.create(slot=slot, employee=worker, starts=self.day, role="regular")
        self.roster.duties[self.day.isoformat()] = [["Asha", "Cedar", "CS"], ["Asha", "Cedar", "ACC"]]
        self.roster.save()
        response = self.post("validate-roster")
        self.assertEqual(response.context["report"]["warnings"], [("2027-02-01", "Asha")])
        self.assertContains(response, "Preferred days off")
        self.assertContains(self.client.get("/roster/?month=2027-02"), "Preferred days off")
        self.assertEqual(self.post("publish-roster", review=response.context["review"]).status_code, 302)
        self.assertEqual(self.roster.events.get().state, "published")

    def test_clean_publish_edit_lock_and_idempotent_reopen(self):
        original = self.roster.duties.copy()
        self.assertEqual(self.post("publish-roster", review=self.review()).status_code, 302)
        self.assertEqual(self.post("preview-edit").status_code, 409)
        self.assertEqual(self.post("save-edit").status_code, 409)
        self.assertContains(self.client.get("/?month=2027-02"), "Published")
        for _ in range(2):
            self.assertEqual(self.post("reopen-roster").status_code, 302)
        self.roster.refresh_from_db()
        self.assertEqual(self.roster.status, "draft")
        self.assertEqual(self.roster.duties, original)
        self.assertEqual(list(self.roster.events.order_by("pk").values_list("state", flat=True)),
                         ["published", "draft"])

    def test_reasons_required_for_every_gap_and_review_expires_after_reopen(self):
        self.gap()
        DateMinimum.objects.create(slot=self.slot, day=date(2027, 2, 2), minimum=1)
        review = self.review()
        self.assertEqual(self.post("publish-roster", review=review, reason_0="Backup pending", reason_1=" ").status_code, 400)
        self.assertFalse(self.roster.events.exists())
        reasons = {"reason_0": "Backup pending", "reason_1": "Hiring coverage"}
        self.assertEqual(self.post("publish-roster", review=review, **reasons).status_code, 302)
        event = self.roster.events.get()
        self.assertEqual((event.state, event.actor_id), ("published_with_gaps", self.manager.pk))
        self.assertEqual(event.gaps[0], {"day":"2027-02-01", "brand":"Cedar", "process":"CS",
                                         "required":1, "credited":0, "reason":"Backup pending"})
        self.assertEqual(self.post("reopen-roster").status_code, 302)
        self.assertEqual(self.post("publish-roster", review=review, **reasons).status_code, 409)
        self.assertEqual(self.post("publish-roster", review=self.review()).status_code, 400)
        self.assertEqual(self.roster.events.get(pk=event.pk).gaps, event.gaps)

    def test_changed_requirement_or_illegal_duty_blocks_publication(self):
        rule = self.gap()
        review = self.review()
        rule.minimum = 2
        rule.save()
        self.assertEqual(self.post("publish-roster", review=review, reason_0="Approved").status_code, 409)
        self.roster.duties[self.day.isoformat()] = [["Nobody", "Cedar", "CS"]]
        self.roster.save()
        response = self.post("publish-roster", review=self.review(), reason_0="Approved")
        self.assertEqual(response.status_code, 409)
        self.assertFalse(self.roster.events.exists())

    def test_global_validation_and_viewer_permissions(self):
        self.gap()
        self.client.force_login(self.viewer)
        response = self.client.post(reverse("validate-roster", args=[self.roster.pk]) + "?brand=Other")
        self.assertContains(response, "Cedar")
        self.assertEqual(response.context["gaps"][0]["credited"], 0)
        self.assertEqual(self.post("publish-roster").status_code, 403)
        self.assertEqual(self.post("reopen-roster").status_code, 403)

    def test_seventh_workday_blocks_even_when_all_processes_are_staffed(self):
        employee = Employee.objects.create(name="Asha", pod=Pod.objects.create(name="Ops"))
        Allocation.objects.create(slot=self.slot, employee=employee, starts=self.day, role="regular")
        for number in range(1, 8):
            day = date(2027, 2, number)
            DateMinimum.objects.create(slot=self.slot, day=day, minimum=1)
            self.roster.duties[day.isoformat()] = [["Asha", "Cedar", "CS"]]
        self.roster.save()
        validation = self.post("validate-roster")
        self.assertEqual(validation.context["gaps"], [])
        self.assertContains(validation, "consecutive_work")
        self.assertEqual(self.post("publish-roster", review=validation.context["review"]).status_code, 409)
        self.assertFalse(self.roster.events.exists())
        # Close Sunday and release the duty. The six staffed days now pass.
        DateMinimum.objects.filter(slot=self.slot, day=day).delete()
        self.roster.duties[day.isoformat()] = []
        self.roster.save()
        self.assertEqual(self.post("publish-roster", review=self.review()).status_code, 302)
        self.assertEqual(self.roster.events.get().state, "published")
