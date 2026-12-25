import unittest
from public_demo import query,load,EXAMPLES


class PublicTests(unittest.TestCase):
    def test_totals(self):
        self.assertEqual(query('How many orders in 2018?')[2][0]['orders'],54011)
        self.assertEqual(query('total sales')[2][0]['sales_brl'],13591643.70)
        self.assertEqual(query('Average rating by year')[2][1]['mean_rating'],4.09)

    def test_category(self):
        rows=query('Top five categories by sales in 2017')[2]
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0]['sales_brl'],498440.43)

    def test_refusals(self):
        for q in ['sales; drop table orders','top 80 categories','sales in 2025','profit in 2017']:
            with self.assertRaises(ValueError):
                query(q)

    def test_scores(self):
        for scores in load('demo_scores.json').values():
            self.assertEqual(len(scores),len(EXAMPLES))
            self.assertTrue(all(-1<=s<=1 for s in scores))
