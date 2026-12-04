import unittest
from datetime import date

from roster.coverage import Duty, Slot
from roster.month_data import MonthInput, benchmark_month
from roster.month_solver import generate_month
from roster.month_validation import validate_month


class MonthSolverTests(unittest.TestCase):
    def solve_one_date(self, eligible, unavailable, preferred_off=None):
        day = date(2027, 2, 1)
        employees = set().union(*eligible.values())
        inputs = MonthInput(
            dates=[day],
            employees=employees,
            demand={day: {slot: 1 for slot in eligible}},
            eligible=eligible,
            unavailable={day: unavailable},
            history={employee: (False,) * 6 for employee in employees},
            preferred_off=preferred_off or {},
        )
        result = generate_month(inputs)
        self.assertIsNotNone(result.entries, result.status)
        return result.entries[day], validate_month(inputs, result.entries)

    def test_preferred_off_breaks_ties_but_coverage_and_fixed_off_take_priority(self):
        slot = Slot("Cedar", "CS")
        eligible = {slot: {"Ben", "Cy"}}
        preference = {"Ben": 0}
        duties, report = self.solve_one_date(eligible, set(), preference)
        self.assertEqual(duties, [Duty("Cy", slot)])
        self.assertEqual(report["warnings"], [])
        duties, report = self.solve_one_date(eligible, {"Cy"}, preference)
        self.assertEqual(duties, [Duty("Ben", slot)])
        self.assertEqual(report["shortages"], [])
        self.assertEqual(report["warnings"], [("2027-02-01", "Ben")])

    def test_flexible_worker_covers_second_brand(self):
        cedar, kite = Slot("Cedar", "CS"), Slot("Kite", "CS")
        duties, report = self.solve_one_date({cedar: {"Ben", "Cy"}, kite: {"Ben"}}, set())
        self.assertCountEqual(duties, [Duty("Cy", cedar), Duty("Ben", kite)])
        self.assertEqual(report, {"shortages": [], "violations": [], "warnings": []})

    def test_unavailable_sole_owner_leaves_visible_gap(self):
        duties, report = self.solve_one_date({Slot("Cedar", "CS"): {"Asha"}}, {"Asha"})
        self.assertEqual(duties, [])
        self.assertEqual(report, {"shortages": [("2027-02-01", "Cedar", "CS", 1)], "violations": [], "warnings": []})

    def test_week_solves_in_target_image(self):
        inputs = benchmark_month(2027, 2)
        inputs.dates = inputs.dates[:7]
        result = generate_month(inputs)
        self.assertIsNotNone(result.entries, result.status)
        self.assertEqual(validate_month(inputs, result.entries), {"shortages": [], "violations": [], "warnings": []})

    def test_zero_budget_does_not_return_empty_month_as_success(self):
        result = generate_month(benchmark_month(2027, 2), budget_seconds=0)
        self.assertIsNone(result.entries)
