import unittest

from roster.coverage import Slot, validate_day
from roster.scheduler import generate_day


class SolverTests(unittest.TestCase):
    def test_flexible_worker_covers_second_brand(self):
        a, b = Slot("Cedar", "CS"), Slot("Kite", "CS")
        demand = {a: 1, b: 1}
        eligible = {a: {"Ben", "Cy"}, b: {"Ben"}}
        result = generate_day(demand, eligible, set())
        report = validate_day(demand, eligible, set(), result.duties)
        self.assertFalse(report.violations)
        self.assertEqual(sum(c.missing for c in report.coverage.values()), 0)

    def test_shortage_with_sole_worker_unavailable(self):
        slot = Slot("Cedar", "CS")
        result = generate_day({slot: 1}, {slot: {"Asha"}}, {"Asha"})
        self.assertEqual(result.duties, [])
