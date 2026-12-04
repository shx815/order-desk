"""Compare the order-list query on identical data with and without its index."""
import json
import platform
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from orders import CUSTOMER_RANGE_QUERY, connect, init_db, seed_demo, write_transaction, ROOT

SEED = 5003
TRIALS = 51
WARMUPS = 8
PARAMS = (42, "2025-04-01", "2025-10-01")


def populate(db, count):
    seed_demo(db)
    rng = random.Random(SEED)
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    with write_transaction(db):
        db.executemany("INSERT INTO customers VALUES (?, ?, ?)", (
            (i, f"Customer {i}", f"c{i}@example.com") for i in range(4, 501)
        ))
        db.executemany("INSERT INTO orders VALUES (?, ?, ?, 'shipped')", (
            (i, rng.randint(1, 500), (start + timedelta(
                seconds=rng.randrange(365 * 86400)
            )).strftime("%Y-%m-%dT%H:%M:%S.000Z"))
            for i in range(1, count + 1)
        ))
        db.execute("INSERT INTO order_items SELECT id, 1, 1, 2400 FROM orders")


def measure(db):
    plan = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + CUSTOMER_RANGE_QUERY, PARAMS)]
    for _ in range(WARMUPS):
        db.execute(CUSTOMER_RANGE_QUERY, PARAMS).fetchall()
    samples = []
    for _ in range(TRIALS):
        start = perf_counter_ns()
        rows = db.execute(CUSTOMER_RANGE_QUERY, PARAMS).fetchall()
        samples.append((perf_counter_ns() - start) / 1000)
    return {"plan": plan, "median_us": median(samples), "samples_us": samples,
            "rows": [dict(row) for row in rows]}


def run():
    metadata = {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                "system": platform.platform(), "seed": SEED, "customers": 500,
                "warmups": WARMUPS, "trials": TRIALS, "params": PARAMS,
                "sql": CUSTOMER_RANGE_QUERY.strip(), "runs": []}
    with TemporaryDirectory() as temp:
        for count in (10_000, 100_000):
            db = connect(Path(temp) / f"{count}.sqlite3")
            try:
                init_db(db, indexed=False)
                populate(db, count)
                db.execute("ANALYZE")
                baseline = measure(db)
                db.executescript((ROOT / "indexes.sql").read_text())
                db.execute("ANALYZE")
                indexed = measure(db)
                if not baseline["rows"] or baseline["rows"] != indexed["rows"]:
                    raise RuntimeError("Both plans must return the same nonempty ordered result.")
                metadata["runs"].append({"orders": count, "baseline": baseline, "indexed": indexed})
            finally:
                db.close()
    return metadata


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
