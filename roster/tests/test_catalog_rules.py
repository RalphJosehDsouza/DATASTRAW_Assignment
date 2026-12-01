import unittest
from collections import defaultdict
from datetime import date
from roster.calendar_rules import required_staff
from roster.catalog_seed import seed_records


class RulesTests(unittest.TestCase):
    def test_seed_realistic_ownership(self):
        pods, staff, brands, rules, allocations = seed_records()
        self.assertEqual((len(pods), len(staff), len(brands), len(rules)), (4,32,25,90))
        owners = defaultdict(set)
        for person, brand, process, role in allocations:
            if role == "regular":
                owners[brand].add(person)
        self.assertEqual(sum(len(group)==1 for group in owners.values()),20)
        self.assertEqual(len(set(row[0] for row in staff)),32)

    def test_holiday_does_not_reopen_on_monday_minimum(self):
        day = date(2027,2,22)
        self.assertEqual(required_staff(day,"holiday_off",1,{day},{0:2},{}),0)
        self.assertEqual(required_staff(day,"holiday_off",1,{day},{0:2},{day:3}),3)
        self.assertEqual(required_staff(day,"holiday_off",1,set(),{0:2},{}),2)

    def test_sunday_differs_by_process(self):
        day = date(2027,2,7)
        self.assertEqual([required_staff(day,c,1,set(),{},{}) for c in
                ("daily","holiday_off","sunday_holiday_off")], [1,1,0])
