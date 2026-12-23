import json
import unittest
from pathlib import Path
from dashboard_data import aggregate


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads(Path('dashboard_snapshot.json').read_text())

    def test_all_years(self):
        d=aggregate(self.data,'All years')
        self.assertEqual(d['orders'],99441)
        self.assertEqual(d['reviews'],99224)
        self.assertEqual(sum(d['categories'].values()),1359164370)

    def test_year_filters(self):
        self.assertEqual(aggregate(self.data,'2018')['orders'],54011)
        d=aggregate(self.data,'2017')
        self.assertEqual(d['categories'].most_common(1),[('bed_bath_table',49844043)])
        self.assertAlmostEqual(d['rating'],4.09,places=2)

    def test_no_missing_money(self):
        for year in ('2016','2017','2018'):
            d=aggregate(self.data,year)
            self.assertEqual(sum(d['categories'].values()),sum(m['sales'] for m in d['months']))
