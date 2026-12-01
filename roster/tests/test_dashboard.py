from datetime import date

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse

from roster.models import Absence, Allocation, Brand, BrandProcess, Employee, Holiday, Pod, Process, SavedRoster


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("planner")
        cls.user.user_permissions.add(*Permission.objects.filter(content_type__app_label="roster",
            codename__in=("view_savedroster", "change_savedroster")))
        cls.pod = Pod.objects.create(name="North")
        cls.owner = Employee.objects.create(name="Asha", pod=cls.pod, fixed_off=6)
        cls.relief = Employee.objects.create(name="Dev", pod=cls.pod)
        cls.pod.lead = cls.owner
        cls.pod.save()
        cls.brand = Brand.objects.create(name="Cedar")
        cls.cs = Process.objects.create(name="CS")
        cls.day = date(2027, 2, 1)
        for process in (cls.cs, Process.objects.create(name="ACC")):
            slot = BrandProcess.objects.create(brand=cls.brand, process=process)
            for person in (cls.owner, cls.relief):
                Allocation.objects.create(slot=slot, employee=person, starts=cls.day, role="regular")
        cls.other = Brand.objects.create(name="Harbor")
        BrandProcess.objects.create(brand=cls.other, process=cls.cs)
        rows = {f"2027-02-{i:02d}": [] for i in range(1, 29)}
        rows["2027-02-01"] = [["Asha", "Cedar", "CS"], ["Asha", "Cedar", "ACC"]]
        cls.roster = SavedRoster.objects.create(month=cls.day, duties=rows, solver_status="FEASIBLE")

    def setUp(self):
        self.client.force_login(self.user)

    def page(self, view, **params):
        return self.client.get("/roster/", {"month": "2027-02", "view": view, **params})

    def test_one_repair_reconciles_all_five_views(self):
        self.assertEqual(self.page("company").context["headcount"], 1)
        Absence.objects.create(employee=self.owner, starts=self.day, ends=self.day, approved=True, kind="leave")
        self.assertEqual(self.page("company").context["headcount"], 0)
        response = self.client.post(reverse("preview-edit", args=[self.roster.pk]), dict(
            day="2027-02-01", brand="Cedar", process="CS", employee="Dev", action="cover", scope="brand"))
        self.assertEqual(self.client.post(reverse("save-edit", args=[self.roster.pk]),
                                         {"preview": response.context["token"]}).status_code, 302)
        for view, entity in [("company", ""), ("pod", self.pod.pk), ("employee", self.relief.pk),
                             ("brand", self.brand.pk), ("process", self.cs.pk)]:
            response = self.page(view, entity=entity)
            self.assertContains(response, "Dev")
            self.assertContains(response, "Cedar")
            self.assertContains(response, "CS")
            self.assertTrue(any(row[1] == "Harbor" for row in response.context["gaps"]))
            if view in ("company", "pod"):
                self.assertEqual(response.context["headcount"], 1)
            if view in ("brand", "process"):
                cs = next(row for row in response.context["coverage_rows"] if row["slot"].brand == "Cedar"
                          and row["slot"].process == "CS")
                self.assertEqual((cs["credited"], cs["required"]), (1, 1))
        self.assertContains(self.page("employee", entity=self.owner.pk), "Leave")

    def test_calendar_distinguishes_rest_absence_and_unassigned(self):
        rows = self.roster.duties
        for n in range(1, 7):
            rows[f"2027-02-{n:02}"] = [["Dev", "Cedar", "CS"]]
        self.roster.save()
        Holiday.objects.create(day=date(2027, 2, 9), name="Demo holiday")
        Absence.objects.create(employee=self.relief, starts=date(2027, 2, 10), ends=date(2027, 2, 10),
                               kind="comp_off", approved=True)
        page = self.page("employee", entity=self.relief.pk)
        days = page.context["employee_days"]
        self.assertEqual(len(days), 28)
        self.assertEqual(days[6]["status"], "Weekly rest")
        self.assertEqual(days[7]["status"], "Available / unassigned")
        self.assertEqual(days[8]["holiday"], "Demo holiday")
        self.assertEqual(days[9]["status"], "Comp-off")
        self.assertContains(self.page("employee", entity=self.owner.pk), "Fixed off")

    def test_invalid_filters_empty_month_and_view_permissions(self):
        for view, opts in [("missing", {}), ("pod", {"entity": "invalid"}),
                           ("brand", {"entity": "999"}), ("company", {"day": "2027-03-01"})]:
            self.assertEqual(self.page(view, **opts).status_code, 400)
        self.assertContains(self.client.get("/roster/?month=2027-03&view=brand"), "no saved draft")
        self.client.force_login(User.objects.create_user("guest"))
        self.assertEqual(self.page("employee", entity=self.owner.pk).status_code, 403)
