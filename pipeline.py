"""Replay synthetic order events locally, keeping the latest state per order."""
import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def ingest(db, source):
    rejected = 0
    with db, source.open() as stream:
        db.execute("""CREATE TABLE IF NOT EXISTS orders(
            order_id TEXT PRIMARY KEY, updated_at TEXT, status TEXT, amount_cents INTEGER)""")
        for row in csv.DictReader(stream):
            if not row["order_id"] or int(row["amount_cents"]) < 0:
                rejected += 1
                continue
            db.execute("""INSERT INTO orders VALUES
                (:order_id,:updated_at,:status,:amount_cents)
                ON CONFLICT(order_id) DO UPDATE SET
                updated_at=excluded.updated_at, status=excluded.status,
                amount_cents=excluded.amount_cents
                WHERE excluded.updated_at > orders.updated_at""", row)
        count, cents = db.execute("""SELECT count(*), coalesce(sum(amount_cents)
            FILTER (WHERE status='delivered'),0) FROM orders""").fetchone()
    return dict(orders=count, delivered_cents=cents, rejected_in_batch=rejected)


if __name__ == "__main__":
    folder = ROOT / "local"
    folder.mkdir(exist_ok=True)
    connection = sqlite3.connect(folder / "demo.db")
    print(json.dumps(ingest(connection, ROOT / "orders.csv")))
    connection.close()
