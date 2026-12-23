"""HTTP contract checks, with external dependencies replaced by test doubles."""
import unittest
from unittest.mock import patch
try:
    from fastapi.testclient import TestClient
    import api
except ModuleNotFoundError as exc:
    if exc.name != "fastapi":
        raise
    raise unittest.SkipTest("Install requirements-api.txt for HTTP tests") from exc

QUESTION="What are the top 3 categories by sales in 2017 and what did customers complain about?"


class ApiTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch('monitoring.DB',Path(folder)/'metrics.db'))
        self.client=TestClient(api.app)
        self.addCleanup(self.client.close)

    def test_docs(self):
        paths=self.client.get('/openapi.json').json()['paths']
        self.assertEqual(set(paths),{'/metrics','/ask','/analytics','/hybrid','/reviews/search','/health'})

    @patch('api.urlopen',side_effect=OSError('private'))
    def test_degraded_health(self,_):
        result=self.client.get('/health')
        self.assertEqual(result.json()['status'],'degraded')
        self.assertNotIn('private',result.text)

    @patch('agent.gold.warehouse',side_effect=AssertionError)
    def test_preview(self,_):
        r=self.client.post('/ask',json={'question':QUESTION})
        self.assertEqual(r.status_code,200)
        self.assertFalse(r.json()['executed_sql'])
        self.assertEqual(r.headers['Cache-Control'],'no-store')
        self.assertIn('X-Request-ID',r.headers)

    @patch('agent.ask')
    def test_invalid(self,ask):
        for data in [dict(question=" "),dict(question=QUESTION,run='true'),
                     dict(question=QUESTION,sql='DROP'),dict(question='x'*401)]:
            self.assertEqual(self.client.post('/ask',json=data).status_code,422)
        self.assertEqual(self.client.post('/analytics',json=dict(question=QUESTION,run=True)).status_code,422)
        self.assertEqual(self.client.post('/reviews/search',json=dict(question='damage',stars=6)).status_code,422)
        ask.assert_not_called()

    @patch('agent.gold.plan',return_value={'metric':'orders','group':'none'})
    @patch('agent.gold.warehouse',return_value={'id':'demo'})
    @patch('agent.gold.execute',return_value=[{'orders':'54011'}])
    def test_execute(self,execute,*_):
        r=self.client.post('/analytics',json=dict(question='How many orders in 2018?',run=True))
        self.assertTrue(r.json()['executed_sql'])
        self.assertEqual(r.json()['rows'][0]['orders'],'54011')
        execute.assert_called_once()

    @patch('agent.ask',side_effect=OSError('secret path'))
    def test_failure(self,_):
        r=self.client.post('/ask',json=dict(question=QUESTION))
        self.assertEqual(r.status_code,503)
        self.assertNotIn('secret path',r.text)

    def test_busy(self):
        with api.slot:
            r=self.client.post('/ask',json=dict(question=QUESTION))
            self.assertEqual(r.status_code,429)

    @patch('rag.retrieve',return_value=iter([[]]))
    def test_review_filter(self,retrieve):
        r=self.client.post('/reviews/search',json=dict(question='late delivery',stars=2,limit=3))
        self.assertEqual(r.json(),{'sources':[]})
        retrieve.assert_called_once_with(['late delivery'],2,3)

    def test_benchmark_metrics(self):
        self.client.post('/ask',json={'question':QUESTION},headers={'X-CommerceMind-Eval':'1'})
        self.assertEqual(self.client.get('/metrics').json()['requests'],0)
        r=self.client.get('/metrics?benchmark=true').json()
        self.assertEqual(r['by_route'],{'hybrid':1})
        self.assertEqual(r['sql_runs'],0)
        self.assertNotIn(QUESTION,str(r))
        self.assertEqual(self.client.get('/metrics?hours=721').status_code,422)
