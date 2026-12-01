import unittest

from roster.coverage import Coverage, Duty, Slot, validate_day


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.slots = [Slot("Cedar", p) for p in ("CS", "ACC", "NDR", "Retention")]
        self.demand = dict.fromkeys(self.slots, 1)
        self.eligible = {s: {"Asha"} for s in self.slots}
        self.duties = [Duty("Asha", s) for s in self.slots]

    def test_one_person_covers_four_processes(self):
        result = validate_day(self.demand, self.eligible, set(), self.duties)
        self.assertEqual(result.violations, {})
        self.assertEqual(list(result.coverage.values()), [Coverage(1, 1)] * 4)

    def test_full_day_leave_creates_four_visible_gaps(self):
        result = validate_day(self.demand, self.eligible, {"Asha"}, self.duties)
        self.assertEqual(list(result.coverage.values()), [Coverage(1, 0)] * 4)
        self.assertEqual(result.violations, {d: ["unavailable"] for d in self.duties})

    def test_duplicate_never_satisfies_minimum_two(self):
        self.demand[self.slots[0]] = 2
        result = validate_day(self.demand, self.eligible, set(), self.duties + self.duties[:1])
        self.assertEqual(result.coverage[self.slots[0]].missing, 1)
        self.assertEqual(result.violations[self.duties[0]], ["duplicate"])

    def test_cross_brand_booking_withholds_credit_on_both(self):
        kite = Slot("Kite", "CS")
        result = validate_day({kite: 1, self.slots[0]: 1}, {kite: {"Asha"}, **self.eligible},
                              set(), [Duty("Asha", kite), self.duties[0]])
        self.assertEqual(list(result.coverage.values()), [Coverage(1, 0)] * 2)
        self.assertEqual(len(result.violations), 2)

    def test_empty_and_closed_rows_stay_visible(self):
        self.demand[self.slots[0]] = 0
        result = validate_day(self.demand, self.eligible, set(), [])
        self.assertEqual(result.coverage[self.slots[0]], Coverage(0, 0))
        self.assertEqual(result.coverage[self.slots[1]].missing, 1)
