import unittest
from datetime import date

from roster.coverage import Duty, Slot
from roster.month_data import benchmark_month
from roster.month_validation import validate_month


class MonthFixtureTests(unittest.TestCase):
    def test_probe_dimensions(self):
        for year, month, count in ((2027, 2, 28), (2027, 3, 31), (2028, 2, 29)):
            inputs = benchmark_month(year, month)
            self.assertEqual(len(inputs.dates), count)
            self.assertEqual(len(inputs.employees), 32)
            self.assertEqual(len({slot.brand for slot in inputs.eligible}), 25)
            self.assertEqual(inputs.demand[date(year, month, 9)][Slot("Cedar", "ACC")], 0)

    def test_history_crosses_boundary(self):
        inputs = benchmark_month(2027, 2)
        inputs.history["Asha"] = (True,) * 6
        rows = {day: [] for day in inputs.dates}
        rows[inputs.dates[0]] = [Duty("Asha", Slot("Cedar", "CS"))]
        self.assertIn(("2027-02-01", "Asha", "consecutive_work"), validate_month(inputs, rows)["violations"])
        del rows[inputs.dates[-1]]
        with self.assertRaises(ValueError):
            validate_month(inputs, rows)

    def test_independent_feasible_witness_for_each_probe_month(self):
        for year, month in ((2027, 2), (2027, 3), (2028, 2)):
            inputs = benchmark_month(year, month)
            rows = {}
            for day in inputs.dates:
                duties = []
                for slot, n in inputs.demand[day].items():
                    if not n:
                        continue
                    if slot.brand == "Cedar":
                        team = ["Dev" if day.weekday() == 6 else "Asha"]
                    elif slot.brand == "Brand02":
                        team = ["Nia" if day.weekday() == 2 else "Owner02"]
                    elif slot.brand in {"Harbor", "Vale", "Birch", "Elm"}:
                        team = [{"Harbor":"Ira", "Vale":"Kai", "Birch":"Lea", "Elm":"Oli"}[slot.brand]]
                    elif slot.brand == "Kite":
                        team = ["Ben", "Cy"][:n]
                    else:
                        team = sorted(inputs.eligible[slot])[:n]
                    duties.extend(Duty(e, slot) for e in team)
                rows[day] = duties
            self.assertEqual(validate_month(inputs, rows), {"violations": [], "shortages": [], "warnings": []})
