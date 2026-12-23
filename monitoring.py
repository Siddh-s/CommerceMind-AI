"""Local operational measurements. No free-form prompts, model outputs or SQL."""
import math
import sqlite3
import time
from collections import Counter
from contextlib import closing
from pathlib import Path

DB = Path("local/monitoring.sqlite3")
PATHS = {"/ask", "/analytics", "/reviews/search", "/hybrid"}


def record(path, status, elapsed, benchmark, mode="unknown", sources=None, executed=False):
    if path not in PATHS:
        return
    if mode not in {"reviews", "sql", "hybrid", "search"}:
        mode = "unknown"
    now = int(time.time())
    DB.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB, timeout=2)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS events (
        ts INTEGER, endpoint TEXT, code INTEGER, ms INTEGER, benchmark INTEGER,
        mode TEXT, sources INTEGER, executed INTEGER)""")
        db.execute("DELETE FROM events WHERE ts < ?", (now-30*86400,))
        db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?)",
                   (now,path,int(status),round(elapsed),int(benchmark),mode,sources,int(executed)))


def summary(hours=24, benchmark=False):
    rows=[]
    if DB.exists():
        with closing(sqlite3.connect(DB, timeout=2)) as db:
            rows=db.execute("""SELECT endpoint,code,ms,mode,sources,executed,ts FROM events
              WHERE ts>=? AND benchmark=? ORDER BY ts DESC,rowid DESC""",
              (int(time.time())-hours*3600,int(benchmark))).fetchall()
    durations=sorted(r[2] for r in rows)
    def percentile(p):
        return durations[math.ceil(len(rows)*p)-1] if rows else None
    return dict(hours=hours, benchmark=benchmark, requests=len(rows),
                client_errors=sum(400<=r[1]<500 for r in rows),
                server_errors=sum(r[1]>=500 for r in rows),
                p50_ms=percentile(.5),p95_ms=percentile(.95),
                by_route=dict(Counter(r[3] for r in rows)),
                empty_evidence=sum(r[4]==0 for r in rows),sql_runs=sum(r[5] for r in rows),
                recent=[dict(endpoint=r[0],status=r[1],ms=r[2],mode=r[3],sources=r[4],ts=r[6])
                        for r in rows[:20]])
