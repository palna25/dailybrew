"""Core SQLite indexing, search, flagging, and reply suggestions for Part C."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
from typing import Any, Mapping

# Dataset reference time, not the real clock, so stale flags stay reproducible.
DEFAULT_NOW = datetime(2026, 11, 27, 12, 0, 0)
# Orders with status='shipped' strictly older than 7*24h are flagged as stale.
# created_at is used as a proxy for shipment age because shipped_at is unavailable.
STALE_SHIPPED_AGE = timedelta(days=7)

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PACKAGE_DIR / "orders.db"
DEFAULT_ORDERS_CSV = PACKAGE_DIR / "data" / "orders.csv"
DEFAULT_TICKETS_CSV = PACKAGE_DIR / "data" / "tickets.csv"


def parse_now(now: datetime | str | None = None) -> datetime:
    """Return a datetime from None, an ISO timestamp string, or a datetime."""
    if now is None:
        return DEFAULT_NOW
    if isinstance(now, datetime):
        return now
    if isinstance(now, str):
        return datetime.fromisoformat(now.strip())
    raise TypeError(f"Unsupported 'now' value: {type(now).__name__}")


def normalize_phone(raw: str | None) -> str | None:
    """Normalize valid Indian mobile phone formats to 10 digits, or return None.

    Accepts 10-digit numbers starting with 6-9 and supported +91, 91, or
    leading-zero variants. Rejects letters, unsupported prefixes, and
    arbitrary longer numbers instead of taking the last 10 digits blindly.
    """
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None

    has_plus = text.startswith("+")
    body = text[1:] if has_plus else text
    if any(ch not in "0123456789 -()" for ch in body):
        return None

    digits = "".join(ch for ch in body if ch.isdigit())
    if has_plus:
        if len(digits) != 12 or not digits.startswith("91"):
            return None
        phone = digits[2:]
    elif len(digits) == 10:
        phone = digits
    elif len(digits) == 11 and digits.startswith("0"):
        phone = digits[1:]
    elif len(digits) == 12 and digits.startswith("91"):
        phone = digits[2:]
    else:
        return None

    if phone[0] not in "6789":
        return None
    return phone


def _tables_present(conn: sqlite3.Connection) -> bool:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN ('orders', 'tickets')"
    ).fetchall()
    return len(rows) == 2


def _load_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def build_db(
    db_path: str | Path = DEFAULT_DB_PATH,
    rebuild: bool = False,
    orders_csv: str | Path = DEFAULT_ORDERS_CSV,
    tickets_csv: str | Path = DEFAULT_TICKETS_CSV,
) -> sqlite3.Connection:
    """Create or open the SQLite database populated from orders and tickets CSVs."""
    is_memory = str(db_path) == ":memory:"
    if not is_memory:
        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        needs_build = rebuild or (not db_file.exists()) or (db_file.stat().st_size == 0)
        target = str(db_file)
    else:
        needs_build = True
        target = ":memory:"

    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row

    if not needs_build and not _tables_present(conn):
        needs_build = True

    if not needs_build:
        return conn

    order_rows = _load_csv_rows(Path(orders_csv))
    ticket_rows = _load_csv_rows(Path(tickets_csv))

    prepared_orders: list[tuple[Any, ...]] = []
    for row in order_rows:
        phone = normalize_phone(row["customer_phone"])
        if phone is None:
            raise ValueError(f"Invalid customer phone in orders CSV: {row['customer_phone']!r}")
        prepared_orders.append((
            row["order_id"].strip().upper(),
            phone,
            row["customer_name"].strip(),
            row["created_at"].strip(),
            row["status"].strip(),
            row["courier"].strip(),
            row["awb"].strip().upper(),
            row["pincode"].strip(),
            row["items"].strip(),
            int(row["total"]),
        ))

    prepared_tickets: list[tuple[Any, ...]] = []
    for row in ticket_rows:
        phone = normalize_phone(row["customer_phone"])
        if phone is None:
            raise ValueError(f"Invalid customer phone in tickets CSV: {row['customer_phone']!r}")
        prepared_tickets.append((
            row["ticket_id"].strip(),
            phone,
            row["created_at"].strip(),
            row["channel"].strip(),
            row["message"].strip(),
            row["status"].strip(),
        ))

    with conn:
        conn.execute("DROP TABLE IF EXISTS tickets")
        conn.execute("DROP TABLE IF EXISTS orders")
        conn.execute(
            """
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
        )
        conn.execute(
            """
            CREATE TABLE tickets (
                ticket_id TEXT PRIMARY KEY,
                customer_phone TEXT NOT NULL,
                created_at TEXT NOT NULL,
                channel TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX idx_orders_awb ON orders (awb)")
        conn.execute(
            "CREATE INDEX idx_orders_phone_created ON orders (customer_phone, created_at)"
        )
        conn.execute(
            "CREATE INDEX idx_orders_status_created ON orders (status, created_at)"
        )
        conn.execute(
            "CREATE INDEX idx_tickets_phone_status ON tickets (customer_phone, status)"
        )
        conn.executemany(
            """
            INSERT INTO orders (
                order_id, customer_phone, customer_name, created_at, status,
                courier, awb, pincode, items, total
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            prepared_orders,
        )
        conn.executemany(
            """
            INSERT INTO tickets (
                ticket_id, customer_phone, created_at, channel, message, status
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            prepared_tickets,
        )

    return conn


def is_stale_shipped(order: Mapping[str, Any], now: datetime | str | None = None) -> bool:
    """Return True when status is 'shipped' and created_at is > 7*24h before now."""
    if order["status"] != "shipped":
        return False
    ref_now = parse_now(now)
    created_dt = datetime.fromisoformat(order["created_at"])
    # created_at proxies shipment time because the dataset schema lacks shipped_at.
    return (ref_now - created_dt) > STALE_SHIPPED_AGE


def _enrich_order(row: Mapping[str, Any], ref_now: datetime) -> dict[str, Any]:
    order = dict(row)
    created_dt = datetime.fromisoformat(order["created_at"])
    age = ref_now - created_dt
    order["stale_shipped"] = bool(order["status"] == "shipped" and age > STALE_SHIPPED_AGE)
    order["days_since_created"] = round(age.total_seconds() / 86400, 2)
    return order


def latest_order(
    conn: sqlite3.Connection,
    phone: str,
    now: datetime | str | None = None,
) -> dict[str, Any] | None:
    """Return the customer's newest order by created_at (tie-broken by order_id DESC)."""
    norm_phone = normalize_phone(phone)
    if norm_phone is None:
        return None
    row = conn.execute(
        """
        SELECT * FROM orders
        WHERE customer_phone = ?
        ORDER BY created_at DESC, order_id DESC
        LIMIT 1
        """,
        (norm_phone,),
    ).fetchone()
    if row is None:
        return None
    return _enrich_order(row, parse_now(now))


def _orders_for_phone(
    conn: sqlite3.Connection,
    phone: str,
    ref_now: datetime,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT * FROM orders
        WHERE customer_phone = ?
        ORDER BY created_at DESC, order_id DESC
        """,
        (phone,),
    ).fetchall()
    return [_enrich_order(row, ref_now) for row in rows]


def search(
    conn: sqlite3.Connection,
    query: str,
    now: datetime | str | None = None,
) -> dict[str, Any]:
    """Search by phone, order_id, or AWB and return all orders for that customer."""
    ref_now = parse_now(now)
    raw_query = (query or "").strip()
    if not raw_query:
        return {
            "found": False,
            "matched_by": None,
            "query": raw_query,
            "customer": None,
            "orders": [],
            "message": "No match found: empty query.",
        }

    matched_by: str | None = None
    orders: list[dict[str, Any]] = []

    norm_phone = normalize_phone(raw_query)
    if norm_phone is not None:
        orders = _orders_for_phone(conn, norm_phone, ref_now)
        if orders:
            matched_by = "phone"
    else:
        # Stored order_id and non-empty awb values are uppercase, so normalizing
        # the input in Python lets SQLite use the primary key and idx_orders_awb.
        upper_query = raw_query.upper()
        order_hit = conn.execute(
            "SELECT customer_phone FROM orders WHERE order_id = ?",
            (upper_query,),
        ).fetchone()
        if order_hit is not None:
            matched_by = "order_id"
            orders = _orders_for_phone(conn, order_hit["customer_phone"], ref_now)
        else:
            awb_hit = conn.execute(
                "SELECT customer_phone FROM orders WHERE awb = ?",
                (upper_query,),
            ).fetchone()
            if awb_hit is not None:
                matched_by = "awb"
                orders = _orders_for_phone(conn, awb_hit["customer_phone"], ref_now)

    if not orders or matched_by is None:
        return {
            "found": False,
            "matched_by": None,
            "query": raw_query,
            "customer": None,
            "orders": [],
            "message": f"No order or customer found matching '{raw_query}'.",
        }

    customer = {
        "name": orders[0]["customer_name"],
        "phone": orders[0]["customer_phone"],
    }
    return {
        "found": True,
        "matched_by": matched_by,
        "query": raw_query,
        "customer": customer,
        "orders": orders,
        "message": None,
    }


def suggest_reply(
    order: Mapping[str, Any] | None,
    ticket: Mapping[str, Any] | None = None,
    now: datetime | str | None = None,
) -> str:
    """Return a deterministic KB-grounded draft reply for a customer's latest order."""
    del ticket  # Kept in signature for caller consistency and future channel/message hooks.
    ref_now = parse_now(now)

    if order is None:
        return (
            "Hi there,\n\n"
            "We could not find an order linked to this phone number. "
            "Could you please share your order number or the registered phone number "
            "used when placing the order so we can help check?\n\n"
            "Best regards,\nDaily Brew support team"
        )

    first_name = str(order["customer_name"]).strip().split()[0]
    order_id = order["order_id"]
    status = order["status"]

    if status == "packed":
        body = (
            f"Your order {order_id} is currently packed and has not shipped yet. "
            "Orders ship in 1-2 business days, and once it ships you will receive "
            "an SMS with the courier name and AWB tracking number."
        )
    elif status == "shipped":
        courier = order["courier"]
        awb = order["awb"]
        if is_stale_shipped(order, ref_now):
            body = (
                f"Your order {order_id} is marked as shipped via {courier} (AWB: {awb}). "
                "We understand waiting for an order can be frustrating. "
                f"You can track the latest status on {courier}'s website; delivery "
                "usually takes 3-7 business days depending on your pin code. "
                "Please reply here or reach out to our support team (Monday to "
                "Saturday, 10 am to 7 pm IST) if you need further assistance."
            )
        else:
            body = (
                f"Your order {order_id} has shipped via {courier} (AWB: {awb}). "
                f"You can track it on {courier}'s website. Delivery takes 3-7 business "
                "days depending on your pin code."
            )
    elif status == "delivered":
        body = (
            f"Your order {order_id} is marked as delivered. "
            "Could you please check with your neighbours or building reception, "
            "and reply to this message if it is still not received?"
        )
    elif status == "returned":
        body = (
            f"Your order {order_id} is marked as returned to us. "
            "Please reply here or contact our support team (Monday to Saturday, "
            "10 am to 7 pm IST) so a team member can review the return and "
            "assist with next steps."
        )
    else:
        raise ValueError(f"Unsupported order status: {status!r}")

    return f"Hi {first_name},\n\n{body}\n\nBest regards,\nDaily Brew support team"


def flags_summary(
    conn: sqlite3.Connection,
    now: datetime | str | None = None,
) -> dict[str, Any]:
    """Return stale shipped orders (> 7*24h) and customers with > 1 open ticket."""
    ref_now = parse_now(now)

    shipped_rows = conn.execute(
        """
        SELECT * FROM orders
        WHERE status = 'shipped'
        ORDER BY created_at ASC, order_id ASC
        """
    ).fetchall()
    stale_shipped_orders = [
        _enrich_order(row, ref_now)
        for row in shipped_rows
        if is_stale_shipped(row, ref_now)
    ]

    multi_rows = conn.execute(
        """
        SELECT customer_phone, COUNT(*) AS open_ticket_count
        FROM tickets
        WHERE status = 'open'
        GROUP BY customer_phone
        HAVING COUNT(*) > 1
        ORDER BY open_ticket_count DESC, customer_phone ASC
        """
    ).fetchall()

    multi_ticket_customers: list[dict[str, Any]] = []
    for row in multi_rows:
        phone = row["customer_phone"]
        name_row = conn.execute(
            "SELECT customer_name FROM orders WHERE customer_phone = ? LIMIT 1",
            (phone,),
        ).fetchone()
        ticket_rows = conn.execute(
            """
            SELECT ticket_id FROM tickets
            WHERE customer_phone = ? AND status = 'open'
            ORDER BY created_at ASC, ticket_id ASC
            """,
            (phone,),
        ).fetchall()
        multi_ticket_customers.append({
            "customer_phone": phone,
            "customer_name": name_row["customer_name"] if name_row else None,
            "open_ticket_count": int(row["open_ticket_count"]),
            "ticket_ids": [t["ticket_id"] for t in ticket_rows],
        })

    return {
        "now": ref_now.isoformat(timespec="seconds"),
        "stale_shipped_orders": stale_shipped_orders,
        "multi_ticket_customers": multi_ticket_customers,
    }


def open_tickets_view(
    conn: sqlite3.Connection,
    now: datetime | str | None = None,
) -> list[dict[str, Any]]:
    """Build enriched view for every open ticket with flags and suggested reply."""
    ref_now = parse_now(now)

    open_rows = conn.execute(
        """
        SELECT * FROM tickets
        WHERE status = 'open'
        ORDER BY created_at DESC, ticket_id DESC
        """
    ).fetchall()

    count_rows = conn.execute(
        """
        SELECT customer_phone, COUNT(*) AS open_count
        FROM tickets
        WHERE status = 'open'
        GROUP BY customer_phone
        """
    ).fetchall()
    open_counts = {row["customer_phone"]: int(row["open_count"]) for row in count_rows}

    entries: list[dict[str, Any]] = []
    for ticket_row in open_rows:
        ticket = dict(ticket_row)
        phone = ticket["customer_phone"]
        customer_orders = _orders_for_phone(conn, phone, ref_now)
        latest = customer_orders[0] if customer_orders else None
        other_stale = [order for order in customer_orders[1:] if order["stale_shipped"]]

        open_count = open_counts.get(phone, 0)
        flags = {
            "stale_shipped_latest": bool(latest and latest["stale_shipped"]),
            "multi_open_tickets": open_count > 1,
            "no_orders": latest is None,
        }
        customer = {
            "name": latest["customer_name"] if latest else None,
            "phone": phone,
        }
        entries.append({
            "ticket": ticket,
            "customer": customer,
            "latest_order": latest,
            "other_stale_shipped_orders": other_stale,
            "open_ticket_count": open_count,
            "flags": flags,
            "suggested_reply": suggest_reply(latest, ticket, ref_now),
        })

    return entries


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily Brew internal order lookup CLI.")
    parser.add_argument(
        "command",
        choices=["search", "open-tickets", "flags"],
        help="Action to run.",
    )
    parser.add_argument("query", nargs="?", default="", help="Phone, order ID, or AWB for search.")
    parser.add_argument(
        "--now",
        default=DEFAULT_NOW.isoformat(timespec="seconds"),
        help="Reference ISO timestamp (default: dataset reference time).",
    )
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB_PATH),
        help="Path to SQLite database.",
    )
    parser.add_argument("--rebuild", action="store_true", help="Rebuild database from CSVs.")
    args = parser.parse_args()

    conn = build_db(args.db, rebuild=args.rebuild)
    try:
        if args.command == "search":
            output = search(conn, args.query, now=args.now)
        elif args.command == "open-tickets":
            output = open_tickets_view(conn, now=args.now)
        else:
            output = flags_summary(conn, now=args.now)
        print(json.dumps(output, indent=2, ensure_ascii=False))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
