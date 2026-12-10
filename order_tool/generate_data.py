"""Seeded synthetic order dataset generator for Daily Brew (Part C).

Expands ``order_tool/data/orders.csv`` from the 4 original sample orders to
1,000 total records using only the Python standard library. Preserves the
4 original orders and 2 original tickets verbatim and produces identical output
on every run.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import random

SEED = 42
REFERENCE_TIMESTAMP = "2026-11-27T12:00:00"
REFERENCE_NOW = datetime.fromisoformat(REFERENCE_TIMESTAMP)
TARGET_TOTAL_ORDERS = 1000

DATA_DIR = Path(__file__).resolve().parent / "data"
ORDERS_PATH = DATA_DIR / "orders.csv"
TICKETS_PATH = DATA_DIR / "tickets.csv"

ORDERS_HEADER = (
    "order_id,customer_phone,customer_name,created_at,status,"
    "courier,awb,pincode,items,total"
)
ORIGINAL_ORDER_LINES = [
    'DB10231,9876500011,Asha R,2026-11-20T10:12:00,shipped,Delhivery,DL883201,560034,"Cold Brew 6-pack x1",540',
    'DB10232,9876500022,Rohit K,2026-11-21T14:40:00,delivered,BlueDart,BD772110,400050,"Beans 250g x2",798',
    'DB10233,9876500011,Asha R,2026-11-25T09:05:00,packed,,,560034,"Instant Coffee x3",747',
    'DB10234,9876500033,Meera S,2026-11-18T18:22:00,returned,Delhivery,DL883355,110017,"Cold Brew 6-pack x1",540',
]

TICKETS_HEADER = "ticket_id,customer_phone,created_at,channel,message,status"
ORIGINAL_TICKET_LINES = [
    'T501,9876500011,2026-11-26T11:00:00,whatsapp,"where is my order??",open',
    'T502,9876500033,2026-11-26T12:30:00,email,"I never got my coffee, refund please",open',
]

# Unit prices in INR sourced from kb/kb-009.md.
PRODUCT_PRICES: dict[str, int] = {
    "Cold Brew 6-pack": 540,
    "Hazelnut Cold Brew 6-pack": 570,
    "Beans 250g": 399,
    "Instant Coffee": 249,
}

COURIER_PREFIXES: dict[str, str] = {
    "Delhivery": "DL",
    "BlueDart": "BD",
    "Xpressbees": "XB",
    "DTDC": "DT",
}

FIRST_NAMES = [
    "Aarav", "Aditi", "Akash", "Ananya", "Arjun", "Bhavna", "Chirag", "Deepak",
    "Devika", "Divya", "Gaurav", "Harsh", "Isha", "Karan", "Karthik", "Kavya",
    "Kiran", "Lakshmi", "Manish", "Megha", "Neha", "Nikhil", "Nisha", "Pallavi",
    "Pooja", "Pranav", "Priya", "Rahul", "Rajesh", "Rhea", "Rohan", "Sahil",
    "Sanya", "Shreya", "Siddharth", "Sneha", "Suresh", "Tanvi", "Varun", "Vidya",
    "Vikram", "Yash",
]
LAST_INITIALS = list("ABCDGHKLMNPRSTV")

# Representative Indian delivery pin code prefixes by major metro/city.
PINCODE_PREFIXES = [
    "560", "400", "110", "500", "600", "700", "411", "380", "302", "682",
    "226", "462", "160", "395", "440",
]


@dataclass(frozen=True)
class Customer:
    phone: str
    name: str
    pincode: str


def _parse_csv_lines(lines: list[str]) -> list[list[str]]:
    return list(csv.reader(lines))


def _ensure_originals_intact() -> tuple[set[str], set[str]]:
    """Verify existing sample rows are intact and return reserved phones and AWBs."""
    expected_order_rows = _parse_csv_lines([ORDERS_HEADER, *ORIGINAL_ORDER_LINES])
    if ORDERS_PATH.exists():
        with ORDERS_PATH.open("r", encoding="utf-8", newline="") as handle:
            existing_rows = list(csv.reader(handle))
        if len(existing_rows) < len(expected_order_rows):
            raise ValueError("Existing orders.csv has fewer than 4 sample orders.")
        if existing_rows[: len(expected_order_rows)] != expected_order_rows:
            raise ValueError(
                "Original 4 sample orders in orders.csv do not match expected records."
            )

    expected_ticket_rows = _parse_csv_lines([TICKETS_HEADER, *ORIGINAL_TICKET_LINES])
    if TICKETS_PATH.exists():
        with TICKETS_PATH.open("r", encoding="utf-8", newline="") as handle:
            existing_tickets = list(csv.reader(handle))
        if existing_tickets != expected_ticket_rows:
            raise ValueError(
                "Existing tickets.csv does not match the 2 preserved sample tickets."
            )

    reserved_phones = {row[1] for row in expected_order_rows[1:]}
    reserved_awbs = {row[6] for row in expected_order_rows[1:] if row[6]}
    return reserved_phones, reserved_awbs


def _build_customer_pool(
    rng: random.Random,
    count: int,
    reserved_phones: set[str],
) -> list[Customer]:
    """Build deterministic synthetic Indian customers outside the 3 sample phones."""
    used_phones = set(reserved_phones)
    customers: list[Customer] = []
    while len(customers) < count:
        first_digit = rng.choice(["6", "7", "8", "9"])
        rest = "".join(rng.choices("0123456789", k=9))
        phone = first_digit + rest
        if phone in used_phones:
            continue
        used_phones.add(phone)
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS)}"
        pincode = f"{rng.choice(PINCODE_PREFIXES)}{rng.randint(1, 99):03d}"
        customers.append(Customer(phone=phone, name=name, pincode=pincode))
    return customers


def _assign_customers(
    rng: random.Random,
    pool: list[Customer],
    total_needed: int,
) -> list[Customer]:
    """Assign customers to orders so repeat customers appear frequently."""
    assignments: list[Customer] = []
    # Give every customer at least 1 order, then draw heavily from a repeat subset.
    for customer in pool:
        if len(assignments) >= total_needed:
            break
        assignments.append(customer)

    repeat_pool = pool[: max(1, len(pool) // 2)]
    while len(assignments) < total_needed:
        assignments.append(rng.choice(repeat_pool))

    rng.shuffle(assignments)
    return assignments


def _random_timestamp_in_offset_range(
    rng: random.Random,
    min_seconds_ago: int,
    max_seconds_ago: int,
) -> str:
    offset_seconds = rng.randint(min_seconds_ago, max_seconds_ago)
    ts = REFERENCE_NOW - timedelta(seconds=offset_seconds)
    return ts.isoformat(timespec="seconds")


def _build_status_and_timestamps(rng: random.Random) -> list[tuple[str, str]]:
    """Create 996 (status, created_at) pairs covering all required edge cases."""
    seven_days = 7 * 24 * 3600
    specs: list[tuple[str, str]] = []

    # 150 packed orders (mostly recent; a few older to test non-shipped handling).
    for i in range(150):
        if i < 5:
            ts = _random_timestamp_in_offset_range(rng, seven_days + 3600, 12 * 24 * 3600)
        else:
            ts = _random_timestamp_in_offset_range(rng, 1800, 5 * 24 * 3600)
        specs.append(("packed", ts))

    # 250 shipped orders: >7d, ==7d, and <7d relative to REFERENCE_NOW.
    # Include tight boundary cases around the 7-day threshold.
    shipped_gt_7d_boundaries = [seven_days + 60, seven_days + 3600, seven_days + 3601]
    for offset in shipped_gt_7d_boundaries:
        specs.append(("shipped", (REFERENCE_NOW - timedelta(seconds=offset)).isoformat(timespec="seconds")))
    for _ in range(57):
        ts = _random_timestamp_in_offset_range(rng, seven_days + 3600, 21 * 24 * 3600)
        specs.append(("shipped", ts))

    exact_7d_ts = (REFERENCE_NOW - timedelta(days=7)).isoformat(timespec="seconds")
    for _ in range(15):
        specs.append(("shipped", exact_7d_ts))

    shipped_lt_7d_boundaries = [seven_days - 60, seven_days - 3600]
    for offset in shipped_lt_7d_boundaries:
        specs.append(("shipped", (REFERENCE_NOW - timedelta(seconds=offset)).isoformat(timespec="seconds")))
    for _ in range(173):
        ts = _random_timestamp_in_offset_range(rng, 3600, seven_days - 120)
        specs.append(("shipped", ts))

    # 496 delivered orders: majority >7 days old so stale-order flag excludes them.
    for i in range(496):
        if i < 310:
            ts = _random_timestamp_in_offset_range(rng, seven_days + 3600, 45 * 24 * 3600)
        else:
            ts = _random_timestamp_in_offset_range(rng, 24 * 3600, seven_days)
        specs.append(("delivered", ts))

    # 100 returned orders: majority >7 days old so stale-order flag excludes them.
    for i in range(100):
        if i < 75:
            ts = _random_timestamp_in_offset_range(rng, seven_days + 3600, 45 * 24 * 3600)
        else:
            ts = _random_timestamp_in_offset_range(rng, 2 * 24 * 3600, seven_days)
        specs.append(("returned", ts))

    rng.shuffle(specs)
    return specs


def _generate_items_and_total(rng: random.Random) -> tuple[str, int]:
    products = list(PRODUCT_PRICES.keys())
    num_items = rng.choices([1, 2, 3], weights=[60, 32, 8], k=1)[0]
    chosen = rng.sample(products, k=num_items)

    parts: list[str] = []
    total = 0
    for product in chosen:
        qty = rng.choices([1, 2, 3], weights=[65, 25, 10], k=1)[0]
        parts.append(f"{product} x{qty}")
        total += PRODUCT_PRICES[product] * qty

    return ", ".join(parts), total


def _generate_courier_and_awb(
    rng: random.Random,
    status: str,
    seen_awbs: set[str],
) -> tuple[str, str]:
    if status == "packed":
        return "", ""

    couriers = list(COURIER_PREFIXES.keys())
    courier = rng.choices(couriers, weights=[40, 30, 15, 15], k=1)[0]
    prefix = COURIER_PREFIXES[courier]
    while True:
        awb = f"{prefix}{rng.randint(100000, 999999)}"
        if awb not in seen_awbs:
            seen_awbs.add(awb)
            return courier, awb


def generate_dataset() -> None:
    """Write ``orders.csv`` (1,000 rows) and ensure ``tickets.csv`` (2 rows) exists."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    reserved_phones, seen_awbs = _ensure_originals_intact()

    rng = random.Random(SEED)
    synthetic_count = TARGET_TOTAL_ORDERS - len(ORIGINAL_ORDER_LINES)

    customer_pool = _build_customer_pool(rng, count=380, reserved_phones=reserved_phones)
    assigned_customers = _assign_customers(rng, customer_pool, synthetic_count)
    status_timestamps = _build_status_and_timestamps(rng)

    generated_rows: list[list[str | int]] = []
    for index in range(synthetic_count):
        order_id = f"DB{10235 + index}"
        customer = assigned_customers[index]
        status, created_at = status_timestamps[index]
        courier, awb = _generate_courier_and_awb(rng, status, seen_awbs)
        items, total = _generate_items_and_total(rng)
        generated_rows.append([
            order_id,
            customer.phone,
            customer.name,
            created_at,
            status,
            courier,
            awb,
            customer.pincode,
            items,
            total,
        ])

    with ORDERS_PATH.open("w", encoding="utf-8", newline="") as handle:
        handle.write(ORDERS_HEADER + "\n")
        for line in ORIGINAL_ORDER_LINES:
            handle.write(line + "\n")
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerows(generated_rows)

    if not TICKETS_PATH.exists():
        with TICKETS_PATH.open("w", encoding="utf-8", newline="") as handle:
            handle.write(TICKETS_HEADER + "\n")
            for line in ORIGINAL_TICKET_LINES:
                handle.write(line + "\n")


def validate_dataset() -> dict[str, object]:
    """Validate all constraints on orders.csv and tickets.csv."""
    with ORDERS_PATH.open("r", encoding="utf-8", newline="") as handle:
        orders = list(csv.DictReader(handle))

    with TICKETS_PATH.open("r", encoding="utf-8", newline="") as handle:
        tickets = list(csv.DictReader(handle))

    assert len(orders) == TARGET_TOTAL_ORDERS, f"Expected 1000 orders, got {len(orders)}"
    assert len(tickets) == 2, f"Expected 2 tickets, got {len(tickets)}"

    with ORDERS_PATH.open("r", encoding="utf-8", newline="") as handle:
        raw_order_lines = [line.rstrip("\r\n") for line in handle]
    assert raw_order_lines[0] == ORDERS_HEADER
    assert raw_order_lines[1:5] == ORIGINAL_ORDER_LINES

    with TICKETS_PATH.open("r", encoding="utf-8", newline="") as handle:
        raw_ticket_lines = [line.rstrip("\r\n") for line in handle]
    assert raw_ticket_lines[0] == TICKETS_HEADER
    assert raw_ticket_lines[1:3] == ORIGINAL_TICKET_LINES

    order_ids = [row["order_id"] for row in orders]
    assert len(order_ids) == len(set(order_ids)), "Duplicate order_ids found"

    awbs = [row["awb"] for row in orders if row["awb"]]
    assert len(awbs) == len(set(awbs)), "Duplicate non-empty AWBs found"

    for row in orders:
        if row["status"] == "packed":
            assert row["courier"] == "" and row["awb"] == "", (
                f"Packed order {row['order_id']} has courier/awb"
            )
        else:
            assert row["courier"] != "" and row["awb"] != "", (
                f"Non-packed order {row['order_id']} missing courier/awb"
            )

        # Verify total consistency against product prices.
        computed = 0
        for part in row["items"].split(", "):
            name, qty_str = part.rsplit(" x", 1)
            computed += PRODUCT_PRICES[name] * int(qty_str)
        assert computed == int(row["total"]), (
            f"Total mismatch on {row['order_id']}: {computed} != {row['total']}"
        )

    phone_counts: dict[str, int] = {}
    phone_names: dict[str, set[str]] = {}
    for row in orders:
        phone = row["customer_phone"]
        phone_counts[phone] = phone_counts.get(phone, 0) + 1
        phone_names.setdefault(phone, set()).add(row["customer_name"])

    assert all(len(names) == 1 for names in phone_names.values()), (
        "Inconsistent customer names for the same phone number"
    )
    repeat_customers = sum(1 for count in phone_counts.values() if count > 1)
    assert repeat_customers > 0, "No repeat customers found"

    status_counts: dict[str, int] = {}
    shipped_gt_7d = 0
    shipped_eq_7d = 0
    shipped_lt_7d = 0
    old_delivered = 0
    old_returned = 0

    seven_days = timedelta(days=7)
    for row in orders:
        status = row["status"]
        status_counts[status] = status_counts.get(status, 0) + 1
        age = REFERENCE_NOW - datetime.fromisoformat(row["created_at"])

        if status == "shipped":
            if age > seven_days:
                shipped_gt_7d += 1
            elif age == seven_days:
                shipped_eq_7d += 1
            else:
                shipped_lt_7d += 1
        elif status == "delivered" and age > seven_days:
            old_delivered += 1
        elif status == "returned" and age > seven_days:
            old_returned += 1

    assert set(status_counts.keys()) == {"packed", "shipped", "delivered", "returned"}
    assert shipped_gt_7d > 0 and shipped_eq_7d > 0 and shipped_lt_7d > 0
    assert old_delivered > 0 and old_returned > 0

    return {
        "total_orders": len(orders),
        "total_tickets": len(tickets),
        "unique_customers": len(phone_counts),
        "repeat_customers": repeat_customers,
        "unique_non_empty_awbs": len(awbs),
        "status_counts": status_counts,
        "shipped_gt_7d": shipped_gt_7d,
        "shipped_eq_7d": shipped_eq_7d,
        "shipped_lt_7d": shipped_lt_7d,
        "old_delivered": old_delivered,
        "old_returned": old_returned,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate 1,000 reproducible synthetic Daily Brew orders."
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate orders.csv and tickets.csv after generation.",
    )
    args = parser.parse_args()

    generate_dataset()
    if args.validate:
        summary = validate_dataset()
        print(f"Reference timestamp: {REFERENCE_TIMESTAMP} | Seed: {SEED}")
        for key, value in summary.items():
            print(f"{key}: {value}")


if __name__ == "__main__":
    main()
