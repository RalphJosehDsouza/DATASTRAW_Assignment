import unittest

from roster.month_data import benchmark_month
from roster.month_solver import generate_month
from roster.month_validation import validate_month


class MonthSolverTests(unittest.TestCase):
    def test_week_solves_in_target_image(self):
        inputs = benchmark_month(2027, 2)
        inputs.dates = inputs.dates[:7]
        result = generate_month(inputs)
        self.assertIsNotNone(result.entries, result.status)
        self.assertEqual(validate_month(inputs, result.entries), {"shortages": [], "violations": []})

    def test_zero_budget_does_not_return_empty_month_as_success(self):
        result = generate_month(benchmark_month(2027, 2), budget_seconds=0)
        self.assertIsNone(result.entries)
