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
