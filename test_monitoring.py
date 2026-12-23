import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import monitoring as m
import evaluate


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(m,'DB',Path(folder)/'test.db'))

    def test_isolation_and_latency(self):
        for ms in range(1,21):
            m.record('/ask',200,ms,False,'reviews',2)
        m.record('/analytics',422,5,True)
        m.record('/metrics',200,1000,False)
        m.record('/health',200,1000,False)
        result=m.summary()
        self.assertEqual((result['requests'],result['p50_ms'],result['p95_ms']),(20,10,19))
        self.assertEqual(m.summary(benchmark=True)['client_errors'],1)

    def test_retention(self):
        with patch.object(m.time,'time',return_value=1):
            m.record('/ask',503,500,False)
        m.record('/ask',200,10,False,'reviews',0)
        self.assertEqual(m.summary(720)['requests'],1)
        self.assertEqual(m.summary()['empty_evidence'],1)

    def test_no_free_text(self):
        m.record('/ask',500,9,False,'secret phrase')
        self.assertNotIn(b'secret phrase',m.DB.read_bytes())
        self.assertEqual(m.summary()['server_errors'],1)

    def test_no_live_sql(self):
        for _,path,body,_ in evaluate.cases():
            self.assertFalse(body.get('run',False))

    def test_regression_routes(self):
        for mode,questions in evaluate.PARAPHRASES.items():
            for question in questions:
                with self.subTest(question=question):
                    self.assertEqual(evaluate.route(question),mode)
