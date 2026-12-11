# HANDOFF.md

Shared notes between the human, Codex and Antigravity. **Append only.** Newest entry at the bottom. Format:

```
## [tool or human] YYYY-MM-DD HH:MM
Done: ...
Unfinished: ...
Need from others: ...
```

## [human] 2026-12-10
Done: repo skeleton created from starter pack. Nothing implemented yet.
Unfinished: everything. Next up: Codex runs baseline on 2 questions; Antigravity starts Part C.
Need from others: none yet.

## [antigravity] 2026-12-10 23:25
Done: created `order_tool/data/orders.csv` (expanded to 1,000 rows preserving the 4 sample orders), `order_tool/data/tickets.csv` (preserving the 2 sample tickets), and `order_tool/generate_data.py` (seeded standard-library generator with `SEED=42`, reference timestamp `2026-11-27T12:00:00`, repeat customers, KB-aligned pricing, and shipment-age edge cases). Validated all 9 checks including byte-identical reruns.
Unfinished: Part C SQLite schema/indexing, phone normalization, order search, stale-shipment and multi-ticket flags, suggested replies, and UI/CLI.
Need from others: none yet.

## [antigravity] 2026-12-11 17:05
Done: Task A1 on `part-c` — extended `order_tool/generate_data.py` with 14 deterministic extra tickets (`T503`–`T516`, 16 total: 13 open, 3 closed) covering X1–X10 while preserving the 2 original tickets and `orders.csv` (1,000 rows, LF-normalized SHA-256 `45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`); implemented `order_tool/core.py` (Indian mobile phone normalization, SQLite schema and indexes built from CSVs, parameterised search by phone/order_id/AWB, `latest_order`, KB-grounded `suggest_reply`, `open_tickets_view`, `flags_summary`, and CLI); added 10 deterministic `unittest` tests in `order_tool/tests/test_core.py` using temporary DBs. Run/test commands from repo root: `.\.venv\Scripts\python.exe order_tool/generate_data.py --validate`, `.\.venv\Scripts\python.exe -m unittest discover -s order_tool/tests -v`, and `.\.venv\Scripts\python.exe order_tool/core.py search 9876500011 --now 2026-11-27T12:00:00` (also `open-tickets` and `flags`).
Unfinished: Task A2 (Flask UI and bench script). Do not start A2 until human review.
Need from others: human review of Task A1 on `part-c`.

## [antigravity] 2026-12-11 17:20
Done: Task A1 review fixes on `part-c` — replaced `UPPER(...)` column filters in `order_tool/core.py` with Python-uppercased parameterised equality (`order_id = ?`, `awb = ?`) and uppercase normalization on load so SQLite uses `sqlite_autoindex_orders_1` and `idx_orders_awb` instead of full table scans (verified via `EXPLAIN QUERY PLAN`); removed unsupported courier-investigation, unverified-delay, and damaged-product refund claims from `suggest_reply` for stale-shipped, delivered, and returned orders; added `test_indexed_order_id_and_awb_query_plans` and updated reply grounding assertions in `order_tool/tests/test_core.py` (11/11 tests passing).
Unfinished: Task A2 (Flask UI and bench script). Waiting for human review before starting A2.
Need from others: human review of Task A1 fixes on `part-c`.

## [antigravity] 2026-12-11 17:58
Done: Task A2 on `part-c` — built minimal Flask internal support page in `order_tool/app.py` and `order_tool/templates/index.html` (auto-builds `order_tool/orders.db` on startup if missing, binds to `127.0.0.1` with `debug=False`, displays `--now` at top, `GET /?q=...` search by phone/order ID/AWB capped at 100 chars with Jinja auto-escaping on, open-tickets queue with editable `<textarea>` + Copy reply button + demo-only notice, and flags summary for stale shipped orders and multi-open-ticket customers); added 7 Flask test-client tests in `order_tool/tests/test_app.py` (all 18 tests in `order_tool/tests` passing). Exact run command from repo root: `.\.venv\Scripts\python.exe order_tool/app.py` (optional flags: `--now 2026-11-27T12:00:00`, `--port 5000`, `--rebuild`).
Unfinished: Part C bench script (if scheduled next) and human review/merge of `part-c`.
Need from others: human review of Task A2 on `part-c`.

## [human] 2026-12-11 18:14
Done: Reviewed Task A2 through code inspection, automated tests and manual browser testing. Identified a Jinja dictionary attribute collision in the Items column that existing tests missed. Replaced order.items with explicit dictionary-key access and added three regression assertions. All 18 tests passed. Phone, order ID, AWB and unknown-customer searches verified.
Unfinished: Task A3 scale benchmark and Task A4 final polish. Antigravity quota exhausted after successfully committing A2.
Need from others: Transfer remaining Part C tasks to Codex after Part B completion and human authorization.

## [human] 2026-12-11
Done: Part B finalized and pushed at e40aaa0. Part C A2 reviewed, corrected, tested and pushed at 87a1e43.
Unfinished: A3 scale benchmark and A4 final usability improvements.
Need from others: Codex is authorized to take over A3 and A4 because Antigravity has exhausted its quota.

## [codex] 2026-12-11 18:48
Done: Task A3 — added `order_tool/bench_scale.py` and generated `order_tool/BENCH.md` from a successful benchmark run. It creates a temporary SQLite database with 100,000 synthetic orders across 30,000 distinct customer identities and all four statuses, runs the same 1,000 phone, order-ID, and AWB searches per configuration through `core.search`, repeats the stale-shipment query 100 times per configuration, verifies stale order IDs match, and records query plans. The secondary-index-free run retains the order-ID primary-key index. All 18 Part C tests pass; the existing orders CSV remains 1,000 records with LF-normalized SHA-256 `45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`. Exact benchmark command from the repository root: `.\.venv\Scripts\python.exe order_tool/bench_scale.py`. Assumption: synthetic order timestamps are distributed over the 60 days before `core.DEFAULT_NOW`; phone lookup samples come from customers that have at least one order.
Unfinished: Task A4 final usability improvements; not started in this task.
Need from others: human review of A3 results; A4 remains for a separate task per this prompt's scope.

## [codex] 2026-12-11 18:54
Done: Applied the requested A3 review corrections without rerunning the benchmark or changing recorded latency values. `bench_scale.py` now reports the runtime date on future runs, distinguishes 30,000 generated customer identities from 28,943 distinct phone numbers actually present in the generated orders, and closes SQLite through `with closing(...)`. Added interpretation of the order-ID end-to-end timing, the roughly 6x slower indexed stale SQL result, possible but unproven contributing factors, the separate-query limitation versus `core.flags_summary`, and index-first cache/order effects to both the report and its generator template. The recorded BENCH.md date remains 2026-12-11 and all timing values are preserved. `compileall` succeeded and all 18 Part C tests passed; protected datasets and code remain unchanged.
Unfinished: A4 final usability improvements; not started.
Need from others: human final A3 approval.

## [codex] 2026-12-11 19:05
Done: Completed Task A4 with a focused Flask template polish: added database-derived summary cards and section navigation, collapsed ticket details, clearer search and empty states, responsive table/card layout, warm coffee colours, age-proxy and no-live-courier notes, and explicit temporary-draft wording. Copy feedback now reports success only after the Clipboard API or selection-based fallback returns success; otherwise it gives manual copy steps. Items still render through explicit dictionary-key access. Added app tests for fresh temporary DB creation, empty states, navigation/counts, reply editing and copy feedback. Also applied the two authorized A3 housekeeping corrections: the generated report describes the indexed-to-unindexed median ratio neutrally, and BENCH.md plus its template contain no trailing whitespace. No benchmark was rerun and no recorded measurements or datasets were changed.
Verification: `.\.venv\Scripts\python.exe -m compileall -q order_tool` succeeded; `.\.venv\Scripts\python.exe -m unittest discover -s order_tool/tests -v` passed all 21 tests. LF-normalized orders CSV SHA-256 remains `45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`; orders remain 1,000 rows and tickets 16 rows. Manual browser command from repository root: `.\.venv\Scripts\python.exe order_tool/app.py`; verify `http://127.0.0.1:5000/`, then search `/?q=9876500011`, `/?q=DB10231`, `/?q=DL883201`, and `/?q=UNKNOWN999`; expand a ticket to edit/copy a draft, inspect the flags, and check a narrow viewport. Assumption/limitation: browser rendering and clipboard permission outcomes are not automated by unittest, so the listed manual browser walkthrough remains useful for final visual review.
Unfinished: none in A4. No Part B, backend, dataset, ticket-editing, persistence, authentication, or live courier integration changes were made.
Need from others: human manual browser walkthrough before final merge, including narrow viewport and clipboard permissions.
