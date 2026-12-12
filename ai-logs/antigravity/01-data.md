# Selected development transcript

Source: antigravity-day1-session-2.txt

Selected records in original order; intervening records omitted. Original wording retained except marked redactions and editor metadata removal. Record numbers refer to the extracted text, not the original JSONL.

<!-- Extracted record 1 -->
## USER_EXPLICIT - USER_INPUT

Step: 0

<USER_REQUEST>
Read AGENTS.md and HANDOFF.md first. Verify that the current branch is part-c and the working tree is clean.

You own Part C within order_tool/. Follow the ownership rules in AGENTS.md.

**Task 1: Sample data and reproducible synthetic data generation.**

Create or populate order_tool/data/orders.csv with these exact sample records:

```csv
order_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total
[REDACTED: original sample record]
[REDACTED: original sample record]
[REDACTED: original sample record]
[REDACTED: original sample record]
```

Create or populate order_tool/data/tickets.csv with these exact sample records:

```csv
ticket_id,customer_phone,created_at,channel,message,status
[REDACTED: original sample record]
[REDACTED: original sample record]
```

Write a lightweight, seeded Python generator that expands orders.csv to 1,000 total order records, including the four original records.

Requirements:

- Preserve the original four order records unchanged as the first four records.
- Preserve both original ticket records unchanged.
- Keep the original CSV column names and order.
- Use a fixed random seed and fixed reference date so that generated data is reproducible.
- Make the generator safe to rerun without accumulating duplicate records.
- Generate realistic-looking synthetic Indian customer names, phone numbers, six-digit pin codes, couriers, AWBs, timestamps and product quantities.
- Use the existing four order statuses: packed, shipped, delivered and returned.
- Include repeat customers with consistent customer names and phone numbers.
- Ensure unique order IDs and unique non-empty AWBs.
- Keep courier and AWB empty for packed orders.
- Include shipped orders older than seven days, exactly seven days old and less than seven days old relative to the documented reference timestamp.
- Include old delivered and returned orders for testing that they are not incorrectly flagged later.
- Use realistic product prices and calculate totals consistently. Read the existing knowledge base if necessary, but do not modify it.
- Do not use actual customer information or external personal datasets.
- Use Python's standard library only and explicit UTF-8 encoding.

For testing the future multiple-open-ticket flag, the original tickets must remain unchanged. Do not silently add generated tickets to tickets.csv. We can use a separate test fixture later.

After implementation, run the generator and validate:

1. Exactly 1,000 order records.
2. Original four order records preserved.
3. Original two ticket records preserved.
4. No duplicate order IDs or non-empty AWBs.
5. Repeat customers exist.
6. All four statuses are represented.
7. Packed orders have empty courier and AWB.
8. Required shipment-age edge cases exist.
9. Running the generator twice produces identical data.

Report the files created or modified, generator command, validation results, reference timestamp, assumptions and limitations.

Do not implement SQLite, search, suggested replies, flags, Flask or any other functionality yet. Do not modify Part B files, eval/, kb/, or introduce new dependencies.

Append a concise session summary to HANDOFF.md following AGENTS.md and create a small commit with the message:

[antigravity] add reproducible synthetic order dataset

Explain the implementation in simple language so I can understand and defend it during the interview.
</USER_REQUEST>
[Editor metadata omitted]
[Editor metadata omitted]

---

<!-- Extracted record 23 -->
## MODEL - PLANNER_RESPONSE

Step: 34

I have created the sample datasets, implemented and run the seeded synthetic data generator in `order_tool/`, validated all 9 checks, updated `HANDOFF.md`, and committed on `part-c`.

### Files Created or Modified
- [orders.csv](file:///d:/Daily-Brew/daily-brew/order_tool/data/orders.csv) — 1,000 total order records (the 4 original records unchanged as rows 1–4, plus 996 synthetic records `DB10235`–`DB11230`).
- [tickets.csv](file:///d:/Daily-Brew/daily-brew/order_tool/data/tickets.csv) — the 2 original ticket records (`T501`, `T502`) preserved unchanged.
- [generate_data.py](file:///d:/Daily-Brew/daily-brew/order_tool/generate_data.py) — standard-library-only (`csv`, `random`, `argparse`, `datetime`, `pathlib`, `dataclasses`), UTF-8 generator and validator.
- [HANDOFF.md](file:///d:/Daily-Brew/daily-brew/HANDOFF.md) — appended the session summary.

### Generator Command & Reference Timestamp
- **Command:** `.\.venv\Scripts\python.exe order_tool\generate_data.py --validate`
- **Reference timestamp & seed:** `2026-11-27T12:00:00` (`SEED = 42`)

### Validation Results
All 9 validation checks passed across two consecutive runs:
1. **Exactly 1,000 order records:** `total_orders: 1000`.
2. **Original 4 order records preserved:** verified line-for-line against `ORIGINAL_ORDER_LINES` (`DB10231`–`DB10234`).
3. **Original 2 ticket records preserved:** `total_tickets: 2`, verified line-for-line against `ORIGINAL_TICKET_LINES` (`T501`, `T502`).
4. **No duplicate order IDs or non-empty AWBs:** 1,000 unique `order_id` values; `unique_non_empty_awbs: 849` (matching all non-`packed` orders).
5. **Repeat customers exist:** `unique_customers: 383`, `repeat_customers: 182`, with consistent `(customer_phone, customer_name)` pairs.
6. **All 4 statuses represented:** `shipped: 251`, `delivered: 497`, `packed: 151`, `returned: 101`.
7. **Packed orders have empty courier and AWB:** verified for all 151 `packed` orders; all non-`packed` orders have non-empty `courier` and `awb`.
8. **Shipment-age edge cases (relative to `2026-11-27T12:00:00`):** `shipped_gt_7d: 61` (including 7d+1m and 7d+1h boundaries), `shipped_eq_7d: 15` (`2026-11-20T12:00:00`), `shipped_lt_7d: 175` (including 6d 23h 59m), `old_delivered: 310`, `old_returned: 76`.
9. **Reproducibility across runs:** running the generator twice produced byte-for-byte identical SHA-256 hashes for both `orders.csv` (`45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`) and `tickets.csv` (`0E2D8BB87A5B0D60357594B6700FAEF214DEFA9E7E6EFF48026A993201ECCFEC`).

### Git Commit
- Committed on `part-c` as `a2b489b` (`[antigravity] add reproducible synthetic order dataset`); working tree is clean.

---

### Assumptions & Limitations
- **Item pricing & `total`:** Unit prices come from [kb-009.md](file:///d:/Daily-Brew/daily-brew/kb/kb-009.md) (`Cold Brew 6-pack`: ₹540, `Hazelnut Cold Brew 6-pack`: ₹570, `Beans 250g`: ₹399, `Instant Coffee`: ₹249). `total` is the exact sum of `price * qty` for the line items; optional shipping fees (`kb-013.md`), COD fees, or `BREW15` discounts (`kb-012.md`) are excluded because `orders.csv` has no fee or discount columns.
- **Preserving sample ticket behaviour:** No synthetic orders were generated for the 3 original sample phones (`[REDACTED: phone number]`, `[REDACTED: phone number]`, `[REDACTED: phone number]`), so Asha R's latest order remains `DB10233` (`packed`) and Meera S's remains `DB10234` (`returned`) when testing `T501`/`T502` later.
- **Line endings on Windows:** The script writes `\n` (`lineterminator="\n"`). Git warns that CRLF conversion may occur if checked out differently later; `.gitattributes` was left untouched.

### Simple Explanation (for your interview)
1. **Why a fixed seed + fixed reference date?** Using `random.Random(42)` and a fixed `REFERENCE_NOW` (`2026-11-27T12:00:00`) means anyone running the script gets the exact same 1,000 rows every time—no flaky demos or drifting "7 days old" edge cases.
2. **Why overwrite rather than append?** Appending on each run would create duplicate order IDs and grow the file past 1,000 rows. Instead, `_ensure_originals_intact()` verifies the 4 sample orders and 2 sample tickets have not been altered, and then rewrites `orders.csv` cleanly from the 4 originals plus the deterministic 996 synthetic rows.
3. **How edge cases are guaranteed:** Rather than hoping random sampling hits boundary conditions, `_build_status_and_timestamps()` explicitly allocates orders across the four statuses and injects `shipped` orders that are `< 7 days`, `== 7 days`, and `> 7 days` old (plus old `delivered`/`returned` orders) before shuffling them and assigning sequential IDs `DB10235`–`DB11230`.
4. **How customer & tracking realism works:** We build a pool of 380 synthetic customers (each with one fixed 10-digit Indian mobile number, `First L` name, and 6-digit city pin code), then assign multiple orders to half of that pool so repeat customers share consistent names and phones. `packed` orders always leave `courier` and `awb` blank, while shipped/delivered/returned orders track seen AWBs in a set so no two orders share an AWB.
