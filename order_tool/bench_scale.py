"""Benchmark indexed and unindexed order lookups on temporary synthetic data."""

from __future__ import annotations

from datetime import datetime, timedelta
import math
import random
import sqlite3
import statistics
import sys
import tempfile
import time
from contextlib import closing
from datetime import date
from pathlib import Path

import core


SEED = 20261211
ORDER_COUNT = 100_000
CUSTOMER_COUNT = 30_000
LOOKUP_COUNT = 1_000
NOW = core.DEFAULT_NOW
STATUSES = ("packed", "shipped", "delivered", "returned")
REPORT_PATH = Path(__file__).resolve().parent / "BENCH.md"
STALE_LOOKUP_COUNT = 100

CREATE_ORDERS = """
CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    courier TEXT NOT NULL,
    awb TEXT NOT NULL,
    pincode TEXT NOT NULL,
    items TEXT NOT NULL,
    total INTEGER NOT NULL
)
"""
SECONDARY_INDEXES = (
    "CREATE INDEX idx_orders_awb ON orders (awb)",
    "CREATE INDEX idx_orders_phone_created ON orders (customer_phone, created_at)",
    "CREATE INDEX idx_orders_status_created ON orders (status, created_at)",
)
STALE_SQL = """
SELECT order_id FROM orders
WHERE status = 'shipped' AND created_at < ?
ORDER BY created_at ASC, order_id ASC
"""


def synthetic_rows() -> list[tuple[object, ...]]:
    rng = random.Random(SEED)
    customers: list[tuple[str, str]] = []
    used_phones: set[str] = set()
    while len(customers) < CUSTOMER_COUNT:
        phone = f"{rng.choice('6789')}{rng.randrange(1_000_000_000):09d}"
        if phone not in used_phones:
            used_phones.add(phone)
            customers.append((phone, f"Customer {len(customers):05d}"))
    rows: list[tuple[object, ...]] = []
    for number in range(ORDER_COUNT):
        phone, name = customers[rng.randrange(CUSTOMER_COUNT)]
        created_at = NOW - timedelta(
            days=rng.randrange(61), seconds=rng.randrange(86_400)
        )
        rows.append((
            f"DB{number + 100_000:07d}", phone, name,
            created_at.isoformat(timespec="seconds"), rng.choice(STATUSES),
            "SyntheticCourier", f"AW{number + 200_000:07d}", "560001",
            "Cold Brew 6-pack x1", 540,
        ))
    return rows


def percentile95(values: list[float]) -> float:
    """Return nearest-rank p95, which is well-defined for this sample size."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def timed_searches(conn: sqlite3.Connection, inputs: dict[str, list[str]]) -> dict[str, list[float]]:
    timings: dict[str, list[float]] = {kind: [] for kind in inputs}
    for kind, queries in inputs.items():
        for query in queries:
            started = time.perf_counter()
            result = core.search(conn, query, now=NOW)
            elapsed = (time.perf_counter() - started) * 1000
            if not result["found"]:
                raise RuntimeError(f"Synthetic lookup unexpectedly missed: {kind} {query}")
            timings[kind].append(elapsed)
    return timings


def query_plan(conn: sqlite3.Connection, sql: str, params: tuple[object, ...]) -> list[str]:
    return [str(row[3]) for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]


def plan_groups(conn: sqlite3.Connection) -> dict[str, list[str]]:
    # These are the SQL steps core.search performs for each lookup type.
    phone = "9876500000"
    return {
        "Phone lookup (orders for customer, newest first)": query_plan(
            conn,
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC, order_id DESC",
            (phone,),
        ),
        "Order ID lookup (customer resolution)": query_plan(
            conn, "SELECT customer_phone FROM orders WHERE order_id = ?", ("DB0010000",)
        ),
        "AWB lookup (customer resolution)": query_plan(
            conn, "SELECT customer_phone FROM orders WHERE awb = ?", ("AW0020000",)
        ),
        "Order/AWB lookup (fetch customer's orders)": query_plan(
            conn,
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC, order_id DESC",
            (phone,),
        ),
        "Stale shipped orders (> 7 days)": query_plan(
            conn, STALE_SQL, ((NOW - core.STALE_SHIPPED_AGE).isoformat(timespec="seconds"),)
        ),
    }


def stale_ids(conn: sqlite3.Connection) -> list[str]:
    cutoff = (NOW - core.STALE_SHIPPED_AGE).isoformat(timespec="seconds")
    return [row[0] for row in conn.execute(STALE_SQL, (cutoff,)).fetchall()]


def timed_stale_queries(conn: sqlite3.Connection) -> tuple[list[str], list[float]]:
    timings: list[float] = []
    result: list[str] = []
    for _ in range(STALE_LOOKUP_COUNT):
        started = time.perf_counter()
        result = stale_ids(conn)
        timings.append((time.perf_counter() - started) * 1000)
    return result, timings


def format_table(results: dict[str, list[float]]) -> str:
    lines = ["| Lookup | Median (ms) | p95 (ms) |", "|---|---:|---:|"]
    for kind, values in results.items():
        lines.append(f"| {kind} | {statistics.median(values):.4f} | {percentile95(values):.4f} |")
    return "\n".join(lines)


def format_plans(plans: dict[str, list[str]]) -> str:
    lines: list[str] = []
    for title, details in plans.items():
        lines.append(f"**{title}**")
        lines.extend(f"- `{detail}`" for detail in details)
        lines.append("")
    return "\n".join(lines).rstrip()


def run_benchmark() -> str:
    rng = random.Random(SEED + 1)
    rows = synthetic_rows()
    distinct_order_phones = len({row[1] for row in rows})
    with tempfile.TemporaryDirectory(prefix="daily_brew_scale_") as temp_dir:
        db_path = Path(temp_dir) / "orders_scale.db"
        # Disable prepared-statement reuse so EXPLAIN is recompiled after DDL.
        with closing(sqlite3.connect(db_path, cached_statements=0)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute(CREATE_ORDERS)
            conn.executemany(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows
            )
            conn.commit()
            order_ids = [row[0] for row in rows]
            awbs = [row[6] for row in rows]
            phones_with_orders = [str(row[1]) for row in rows]
            inputs = {
                "Phone (all customer orders)": [rng.choice(phones_with_orders) for _ in range(LOOKUP_COUNT)],
                "Order ID": [rng.choice(order_ids) for _ in range(LOOKUP_COUNT)],
                "AWB": [rng.choice(awbs) for _ in range(LOOKUP_COUNT)],
            }

            for statement in SECONDARY_INDEXES:
                conn.execute(statement)
            conn.commit()
            indexed_plans = plan_groups(conn)
            indexed_timings = timed_searches(conn, inputs)
            indexed_stale, indexed_stale_timings = timed_stale_queries(conn)
            indexed_stale_plan = query_plan(
                conn, STALE_SQL, ((NOW - core.STALE_SHIPPED_AGE).isoformat(timespec="seconds"),)
            )

            for index_name in (
                "idx_orders_awb", "idx_orders_phone_created", "idx_orders_status_created"
            ):
                conn.execute(f"DROP INDEX {index_name}")
            conn.commit()
            remaining_indexes = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'index'"
                )
            }
            if remaining_indexes != {"sqlite_autoindex_orders_1"}:
                raise AssertionError(f"Unexpected indexes remain: {sorted(remaining_indexes)}")
            unindexed_plans = plan_groups(conn)
            unindexed_timings = timed_searches(conn, inputs)
            unindexed_stale, unindexed_stale_timings = timed_stale_queries(conn)
            unindexed_stale_plan = query_plan(
                conn, STALE_SQL, ((NOW - core.STALE_SHIPPED_AGE).isoformat(timespec="seconds"),)
            )

    if indexed_stale != unindexed_stale:
        raise AssertionError("Stale-shipment results differ between index configurations")
    status_counts = {status: sum(row[4] == status for row in rows) for status in STATUSES}
    stale_median_ratio = (
        statistics.median(indexed_stale_timings)
        / statistics.median(unindexed_stale_timings)
    )
    report = f"""# Order lookup scalability benchmark

Run date: {date.today().isoformat()}<br>
Dataset: {ORDER_COUNT:,} synthetic orders, {CUSTOMER_COUNT:,} generated customer identities, {distinct_order_phones:,} distinct customer phones represented in orders<br>
Random seed: {SEED}<br>
Python: {sys.version.split()[0]}<br>
SQLite: {sqlite3.sqlite_version}<br>
Reference time: {NOW.isoformat(timespec='seconds')}<br>
Status counts: {', '.join(f'{status} {count:,}' for status, count in status_counts.items())}

## Results

The tables report median and p95 per lookup in milliseconds, with {LOOKUP_COUNT:,} lookups of each type per configuration.

### Indexed

{format_table(indexed_timings)}

### Without secondary indexes

{format_table(unindexed_timings)}

Order ID lookup remains indexed in the second configuration because the `order_id` primary key is retained. AWB and phone lookups lose their secondary indexes.

## Interpretation

- The full order-ID search is faster with secondary indexes because the customer-history query that follows the primary-key match benefits from `idx_orders_phone_created`. The primary-key index is retained in both configurations; it was not added for the indexed run.
- The stale-shipment SQL query's indexed-to-unindexed median latency ratio is {stale_median_ratio:.1f} ({statistics.median(indexed_stale_timings):.4f} ms indexed / {statistics.median(unindexed_stale_timings):.4f} ms unindexed). A ratio below 1 means the indexed query was faster; above 1 means it was slower. Low selectivity, table-row retrieval, sorting, and cache behaviour are possible contributing factors, not proven causes.
- The stale-shipment timing measures the separate SQL query documented below. It does not measure the full `core.flags_summary` workflow, which also performs Python filtering and additional flag processing.
- Indexed measurements ran first, followed by measurements without secondary indexes. Measurement order and cache effects can influence the results.

## Stale-shipment query

The query selects `status = 'shipped' AND created_at < '{(NOW - core.STALE_SHIPPED_AGE).isoformat(timespec='seconds')}'`, which implements the same strict greater-than-seven-days cutoff as `core.is_stale_shipped` using the reference time in `core.DEFAULT_NOW`. Indexed and unindexed configurations returned the same {len(indexed_stale):,} order IDs.

Indexed plan: `{'; '.join(indexed_stale_plan)}`<br>
Without secondary indexes plan: `{'; '.join(unindexed_stale_plan)}`

| Configuration | Repetitions | Median (ms) | p95 (ms) |
|---|---:|---:|---:|
| With (status, created_at) index | {STALE_LOOKUP_COUNT} | {statistics.median(indexed_stale_timings):.4f} | {percentile95(indexed_stale_timings):.4f} |
| Without secondary indexes | {STALE_LOOKUP_COUNT} | {statistics.median(unindexed_stale_timings):.4f} | {percentile95(unindexed_stale_timings):.4f} |

## Query plans

The order ID and AWB lookup plans show customer resolution; phone plans show fetching and newest-first sorting of all customer orders. `core.search` also fetches the resolved customer's orders after order ID or AWB matching.

### With secondary indexes

{format_plans(indexed_plans)}

### Without secondary indexes

{format_plans(unindexed_plans)}

## Methodology and limitations

- The script creates a disposable SQLite database under the system temporary directory and removes it when the run ends. Orders use the same columns and primary-key definition as `order_tool/core.py`; there are 100,000 rows across all four statuses, 30,000 generated customer identities, and the reported number of distinct customer phones represented in those orders.
- A fixed seed creates the data and the 1,000 query inputs per lookup type. The same query lists are run first with the `awb`, `(customer_phone, created_at)`, and `(status, created_at)` indexes, then after dropping those secondary indexes. The `order_id` primary-key index is preserved.
- Each timed search invokes `core.search`; the timer includes SQL execution, fetched rows, Python order enrichment, and result assembly, using `time.perf_counter`. Median and nearest-rank p95 summarize the 1,000 elapsed times. Index setup, synthetic data generation, and database build time are excluded.
- Stale-shipment results are fetched with the strict cutoff SQL in both configurations and compared by ordered order-ID list. The threshold is exactly seven days before the fixed reference time; equality at the cutoff is excluded.
- These are single-machine timings on synthetic data, not production guarantees. They measure local application lookup logic and SQLite work, not Flask request overhead, browser rendering, network latency, concurrent load, or production storage characteristics. Indexed measurements ran first, so measurement order and cache effects are limitations.
- A B-tree index keeps keys in sorted, searchable pages. For matching predicates, SQLite can seek to a small part of the index and visit matching rows; without a useful secondary index it scans the table. The primary-key B-tree still makes order-ID lookup indexed even when secondary indexes are removed.

Run from the repository root with `.\\.venv\\Scripts\\python.exe order_tool/bench_scale.py`.
"""
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)
    return report


if __name__ == "__main__":
    run_benchmark()
