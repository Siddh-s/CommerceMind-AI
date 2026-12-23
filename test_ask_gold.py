import json
import unittest
from unittest.mock import patch
import ask_gold as gold


class GoldTests(unittest.TestCase):
    def test_rank(self):
        sql=gold.compile_sql('Top five categories by sales in 2017',dict(metric='sales',group='category'))
        self.assertIn('fact_order_items',sql)
        self.assertIn('dim_products',sql)
        self.assertIn('2018-01-01',sql)
        self.assertTrue(sql.endswith('LIMIT 5'))

    def test_single_year(self):
        sql=gold.compile_sql('How many orders in 2018?',dict(metric='orders',group='year'))
        self.assertNotIn('GROUP BY',sql)
        self.assertIn('2018-01-01',sql)

    def test_reject_input(self):
        for q in ['delete orders','sales; drop table products','orders in 2024',
                  'sales in 2016 and 2017','sales in May 2018','top 100 categories','net revenue']:
            with self.subTest(q=q),self.assertRaises(ValueError):
                gold.filters(q)

    def test_no_raw_sql_or_unsafe_joins(self):
        for plan in [dict(metric='sales; DROP TABLE x',group='none'),dict(metric='payments',group='category'),
                     dict(metric='sales',group='none',sql='SELECT 1'),dict(metric='orders',group='secret'),
                     dict(metric='rating',group='seller_state'),dict(metric='unsupported',group='none')]:
            with self.subTest(plan=plan),self.assertRaises(ValueError):
                gold.compile_sql('sales',plan)

    def test_all_supported_plans_are_bounded(self):
        for metric in gold.METRICS:
            for group in gold.GROUPS:
                try:
                    sql=gold.compile_sql('private_keyword',dict(metric=metric,group=group))
                except ValueError:
                    continue
                self.assertNotIn('private_keyword',sql)
                self.assertNotIn(';',sql)
                self.assertTrue(sql.startswith('SELECT ') and sql.endswith('LIMIT 50'))
                self.assertIn('FROM workspace.commercemind.fact_',sql)

    @patch('ask_gold.db')
    def test_cancel_on_timeout(self,db):
        db.return_value={'status':{'state':'CANCELED'}}
        with self.assertRaises(RuntimeError):
            gold.execute('orders',dict(metric='orders',group='none'),'demo')
        request=json.loads(db.call_args.args[-1])
        self.assertEqual(request['on_wait_timeout'],'CANCEL')
        self.assertEqual(request['row_limit'],50)
