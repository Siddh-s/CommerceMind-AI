import unittest
from unittest.mock import Mock,patch
import agent
from check_hybrid import QUESTION


class HybridTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(agent.route(QUESTION),'hybrid')
        self.assertEqual(agent.route('How many orders in 2018?'),'sql')
        self.assertEqual(agent.route('What damage did customers report?'),'reviews')
        self.assertEqual(agent.route('Which high-selling categories have dissatisfied customers and why?'),'hybrid')

    @patch('agent.gold.warehouse',side_effect=AssertionError)
    def test_preview(self,_):
        query=agent.ask(QUESTION)['sql']
        self.assertIn('2017-01-01',query)
        self.assertIn('year(f.purchase_date_key)=2017',query)
        self.assertIn('HAVING count(distinct',query)
        self.assertIn('a.review_id=r.review_id',query)
        self.assertTrue(query.endswith('LIMIT 3'))
        self.assertNotIn(QUESTION,query)

    def test_exclusions(self):
        for q in [QUESTION+'; DROP TABLE test',QUESTION.replace('3','9'),QUESTION+' in 2018']:
            with self.assertRaises(ValueError):
                agent.ask(q)
        with self.assertRaises(ValueError):
            agent.allowed_docs([dict(doc='a',text='t',score=5)])

    def test_scope(self):
        db=Mock()
        db.query.return_value={'ids':[['other']]}
        with self.assertRaises(ValueError):
            agent.linked_sources(db,Mock(),{'selected':{}},None)
        self.assertEqual(db.query.call_args.kwargs['ids'],['selected'])
        self.assertEqual(agent.linked_sources(db,Mock(),{},None),[])

    def test_duplicate_wording(self):
        refs=[dict(doc=d,text='same',score=1) for d in ['b','a']]
        self.assertEqual(agent.allowed_docs(refs)['same']['doc'],'a')
