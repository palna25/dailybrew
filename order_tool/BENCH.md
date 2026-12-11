# Order lookup scalability benchmark

Run date: 2026-12-11<br>
Dataset: 100,000 synthetic orders, 30,000 generated customer identities, 28,943 distinct customer phones represented in orders<br>
Random seed: 20261211<br>
Python: 3.11.8<br>
SQLite: 3.43.1<br>
Reference time: 2026-11-27T12:00:00<br>
Status counts: packed 25,084, shipped 25,091, delivered 24,934, returned 24,891

## Results

The tables report median and p95 per lookup in milliseconds, with 1,000 lookups of each type per configuration.

### Indexed

| Lookup | Median (ms) | p95 (ms) |
|---|---:|---:|
| Phone (all customer orders) | 0.1997 | 0.3285 |
| Order ID | 0.2506 | 0.4355 |
| AWB | 0.3036 | 0.8054 |

### Without secondary indexes

| Lookup | Median (ms) | p95 (ms) |
|---|---:|---:|
| Phone (all customer orders) | 13.3637 | 27.8430 |
| Order ID | 10.8802 | 12.4154 |
| AWB | 22.1038 | 24.9101 |

Order ID lookup remains indexed in the second configuration because the `order_id` primary key is retained. AWB and phone lookups lose their secondary indexes.

## Interpretation

- The full order-ID search is faster with secondary indexes because the customer-history query that follows the primary-key match benefits from `idx_orders_phone_created`. The primary-key index is retained in both configurations; it was not added for the indexed run.
- The stale-shipment SQL query's indexed-to-unindexed median latency ratio is 6.0 (188.4593 ms indexed / 31.4059 ms unindexed). A ratio below 1 means the indexed query was faster; above 1 means it was slower. Low selectivity, table-row retrieval, sorting, and cache behaviour are possible contributing factors, not proven causes.
- The stale-shipment timing measures the separate SQL query documented below. It does not measure the full `core.flags_summary` workflow, which also performs Python filtering and additional flag processing.
- Indexed measurements ran first, followed by measurements without secondary indexes. Measurement order and cache effects can influence the results.

## Stale-shipment query

The query selects `status = 'shipped' AND created_at < '2026-11-20T12:00:00'`, which implements the same strict greater-than-seven-days cutoff as `core.is_stale_shipped` using the reference time in `core.DEFAULT_NOW`. Indexed and unindexed configurations returned the same 22,278 order IDs.

Indexed plan: `SEARCH orders USING INDEX idx_orders_status_created (status=? AND created_at<?); USE TEMP B-TREE FOR RIGHT PART OF ORDER BY`<br>
Without secondary indexes plan: `SCAN orders; USE TEMP B-TREE FOR ORDER BY`

| Configuration | Repetitions | Median (ms) | p95 (ms) |
|---|---:|---:|---:|
| With (status, created_at) index | 100 | 188.4593 | 230.1760 |
| Without secondary indexes | 100 | 31.4059 | 39.6393 |

## Query plans

The order ID and AWB lookup plans show customer resolution; phone plans show fetching and newest-first sorting of all customer orders. `core.search` also fetches the resolved customer's orders after order ID or AWB matching.

### With secondary indexes

**Phone lookup (orders for customer, newest first)**
- `SEARCH orders USING INDEX idx_orders_phone_created (customer_phone=?)`
- `USE TEMP B-TREE FOR RIGHT PART OF ORDER BY`

**Order ID lookup (customer resolution)**
- `SEARCH orders USING INDEX sqlite_autoindex_orders_1 (order_id=?)`

**AWB lookup (customer resolution)**
- `SEARCH orders USING INDEX idx_orders_awb (awb=?)`

**Order/AWB lookup (fetch customer's orders)**
- `SEARCH orders USING INDEX idx_orders_phone_created (customer_phone=?)`
- `USE TEMP B-TREE FOR RIGHT PART OF ORDER BY`

**Stale shipped orders (> 7 days)**
- `SEARCH orders USING INDEX idx_orders_status_created (status=? AND created_at<?)`
- `USE TEMP B-TREE FOR RIGHT PART OF ORDER BY`

### Without secondary indexes

**Phone lookup (orders for customer, newest first)**
- `SCAN orders`
- `USE TEMP B-TREE FOR ORDER BY`

**Order ID lookup (customer resolution)**
- `SEARCH orders USING INDEX sqlite_autoindex_orders_1 (order_id=?)`

**AWB lookup (customer resolution)**
- `SCAN orders`

**Order/AWB lookup (fetch customer's orders)**
- `SCAN orders`
- `USE TEMP B-TREE FOR ORDER BY`

**Stale shipped orders (> 7 days)**
- `SCAN orders`
- `USE TEMP B-TREE FOR ORDER BY`

## Methodology and limitations

- The script creates a disposable SQLite database under the system temporary directory and removes it when the run ends. Orders use the same columns and primary-key definition as `order_tool/core.py`; there are 100,000 rows across all four statuses, 30,000 generated customer identities, and 28,943 distinct customer phones represented in those orders.
- A fixed seed creates the data and the 1,000 query inputs per lookup type. The same query lists are run first with the `awb`, `(customer_phone, created_at)`, and `(status, created_at)` indexes, then after dropping those secondary indexes. The `order_id` primary-key index is preserved.
- Each timed search invokes `core.search`; the timer includes SQL execution, fetched rows, Python order enrichment, and result assembly, using `time.perf_counter`. Median and nearest-rank p95 summarize the 1,000 elapsed times. Index setup, synthetic data generation, and database build time are excluded.
- Stale-shipment results are fetched with the strict cutoff SQL in both configurations and compared by ordered order-ID list. The threshold is exactly seven days before the fixed reference time; equality at the cutoff is excluded.
- These are single-machine timings on synthetic data, not production guarantees. They measure local application lookup logic and SQLite work, not Flask request overhead, browser rendering, network latency, concurrent load, or production storage characteristics. Indexed measurements ran first, so measurement order and cache effects are limitations.
- A B-tree index keeps keys in sorted, searchable pages. For matching predicates, SQLite can seek to a small part of the index and visit matching rows; without a useful secondary index it scans the table. The primary-key B-tree still makes order-ID lookup indexed even when secondary indexes are removed.

Run from the repository root with `.\.venv\Scripts\python.exe order_tool/bench_scale.py`.
