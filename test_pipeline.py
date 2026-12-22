import sqlite3
import unittest
from pipeline import ROOT, ingest


class ReplayTest(unittest.TestCase):
    def test_replay(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for _ in range(2):
            self.assertEqual(ingest(db, ROOT / "orders.csv"),
                             dict(orders=3, delivered_cents=4600, rejected_in_batch=1))
            self.assertEqual(db.execute("SELECT status FROM orders WHERE order_id='A1'").fetchone(),
                             ("delivered",))
