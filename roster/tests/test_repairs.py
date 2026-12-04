import unittest
from datetime import timedelta

from roster.coverage import Duty, Slot
from roster.month_data import benchmark_month
from roster.repairs import candidates, preview


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.data = benchmark_month(2027, 2)
        self.day = self.data.dates[0]
        self.slot = Slot("Cedar", "CS")
        self.rows = {day: [] for day in self.data.dates}
        self.slots = sorted(s for s in self.data.eligible if s.brand == "Cedar")
        self.original = [Duty("Asha", slot) for slot in self.slots]
        self.rows[self.day] = list(self.original)
        self.data.unavailable[self.day].add("Asha")

    def choices(self):
        return candidates(self.data, self.rows, self.day, self.slot)

    def test_finds_relief_and_previews_four_process_replacement_without_writing(self):
        choices, _ = self.choices()
        self.assertEqual([c.employee for c in choices], ["Dev"])
        change = preview(self.data, self.rows, self.day, self.slot, "Dev", "cover", "brand")
        self.assertEqual(set(change.removed), set(self.original))
        self.assertEqual(set(change.added), {Duty("Dev", s) for s in self.slots})
        self.assertTrue(all((r.before, r.after, r.required) == (0, 1, 1) for r in change.counts))
        self.assertEqual(self.rows[self.day], self.original)

    def test_partial_qualification_keeps_other_shortages_visible(self):
        self.data.preferred_off["Dev"] = self.day.weekday()
        self.assertTrue(self.choices()[0][0].prefers_off)
        for slot in self.slots:
            if slot != self.slot:
                self.data.eligible[slot].remove("Dev")
        change = preview(self.data, self.rows, self.day, self.slot, "Dev", "cover", "brand")
        self.assertTrue(change.prefers_off)
        self.assertEqual(change.added, [Duty("Dev", self.slot)])
        self.assertEqual(sum(r.after < r.required for r in change.counts), 3)
        self.assertEqual(change.removed, [Duty("Asha", self.slot)])

    def test_same_brand_work_is_compatible_and_filled_gap_rejected(self):
        self.rows[self.day].append(Duty("Dev", Slot("Cedar", "ACC")))
        self.assertEqual(self.choices()[0][0].employee, "Dev")
        self.rows[self.day].append(Duty("Dev", self.slot))
        with self.assertRaisesRegex(ValueError, "already covered"):
            self.choices()

    def test_cross_brand_and_new_absence_exclude_relief(self):
        self.rows[self.day].append(Duty("Dev", Slot("Kite", "CS")))
        self.assertFalse(self.choices()[0])
        self.assertIn("another brand", " ".join(self.choices()[1]))
        self.rows[self.day].pop()
        self.data.unavailable[self.day].add("Dev")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            preview(self.data, self.rows, self.day, self.slot, "Dev", "cover", "slot")

    def test_rest_checks_both_month_boundaries(self):
        self.data.history["Dev"] = (True,) * 3 + (False,) + (True,) * 2
        for day in self.data.dates[1:5]:
            self.rows[day].append(Duty("Dev", self.slot))
        self.assertFalse(self.choices()[0])
        day = self.data.dates[-1]
        future = {day + timedelta(days=i): {"Dev"} for i in range(1, 7)}
        with self.assertRaisesRegex(ValueError, "six consecutive"):
            preview(self.data, self.rows, day, self.slot, "Dev", "cover", "slot", future)

    def test_explicit_removal_leaves_gap_even_if_employee_was_valid(self):
        self.data.unavailable[self.day].clear()
        change = preview(self.data, self.rows, self.day, self.slot, "Asha", "remove", "slot")
        self.assertEqual(change.removed, [Duty("Asha", self.slot)])
        target = next(r for r in change.counts if r.slot == self.slot)
        self.assertEqual((target.before, target.after), (1, 0))
