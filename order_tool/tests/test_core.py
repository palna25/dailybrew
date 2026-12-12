"""Unit tests for order_tool.core (temporary DBs only, deterministic)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile
import unittest

from order_tool import core


class TestNormalizePhone(unittest.TestCase):
    def test_valid_variants(self) -> None:
        self.assertEqual(core.normalize_phone("9876500011"), "9876500011")
        self.assertEqual(core.normalize_phone(" 98765-00011 "), "9876500011")
        self.assertEqual(core.normalize_phone("(98765) 00011"), "9876500011")
        self.assertEqual(core.normalize_phone("09876500011"), "9876500011")
        self.assertEqual(core.normalize_phone("0 98765-00011"), "9876500011")
        self.assertEqual(core.normalize_phone("919876500011"), "9876500011")
        self.assertEqual(core.normalize_phone("91 98765 00011"), "9876500011")
        self.assertEqual(core.normalize_phone("+919876500022"), "9876500022")
        self.assertEqual(core.normalize_phone("+91 98765-00022"), "9876500022")

    def test_rejects_invalid_and_longer_numbers_and_letters(self) -> None:
        invalid_cases = [
            None,
            "",
            "   ",
            "98765",
            "1234567890",  # does not start with 6-9
            "987650001100",  # arbitrary 12-digit number not starting with 91
            "9198765000112",  # 13 digits
            "12345678901234",  # arbitrary longer number
            "009876500011",
            "+1 9876500011",
            "+09876500011",
            "+91 09876500022",
            "DB10231",
            "DL883201",
            "DB9876500011",
            "9876500011a",
            "' OR '1'='1",
        ]
        for raw in invalid_cases:
            with self.subTest(raw=raw):
                self.assertIsNone(core.normalize_phone(raw))


class TestCoreWithTempDB(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "orders_test.db"
        self.conn = core.build_db(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp_dir.cleanup()

    def test_fresh_db_build_schema_and_indexes(self) -> None:
        self.assertTrue(self.db_path.exists())
        order_count = self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        ticket_count = self.conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        self.assertEqual(order_count, 1000)
        self.assertEqual(ticket_count, 16)

        indexes = {
            row[0]
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            ).fetchall()
        }
        self.assertTrue({
            "idx_orders_awb",
            "idx_orders_phone_created",
            "idx_orders_status_created",
            "idx_tickets_phone_status",
        }.issubset(indexes))

        # Verify rebuild=False reuses existing DB and rebuild=True refreshes cleanly.
        conn2 = core.build_db(self.db_path, rebuild=False)
        conn2.close()
        conn3 = core.build_db(self.db_path, rebuild=True)
        self.assertEqual(conn3.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1000)
        conn3.close()

    def test_indexed_order_id_and_awb_query_plans(self) -> None:
        non_upper = self.conn.execute(
            """
            SELECT COUNT(*) FROM orders
            WHERE order_id != UPPER(order_id)
               OR (awb != '' AND awb != UPPER(awb))
            """
        ).fetchone()[0]
        self.assertEqual(non_upper, 0)

        oid_plan = " ".join(
            str(r[3])
            for r in self.conn.execute(
                "EXPLAIN QUERY PLAN SELECT customer_phone FROM orders WHERE order_id = ?",
                ("DB10231",),
            ).fetchall()
        )
        awb_plan = " ".join(
            str(r[3])
            for r in self.conn.execute(
                "EXPLAIN QUERY PLAN SELECT customer_phone FROM orders WHERE awb = ?",
                ("DL883201",),
            ).fetchall()
        )
        phone_plan = " ".join(
            str(r[3])
            for r in self.conn.execute(
                "EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_phone = ? "
                "ORDER BY created_at DESC, order_id DESC",
                ("9876500011",),
            ).fetchall()
        )

        self.assertIn("USING INDEX", oid_plan)
        self.assertNotIn("SCAN orders", oid_plan)
        self.assertIn("USING INDEX idx_orders_awb", awb_plan)
        self.assertNotIn("SCAN orders", awb_plan)
        self.assertIn("USING INDEX idx_orders_phone_created", phone_plan)
        self.assertNotIn("SCAN orders", phone_plan)

        # Lowercase and mixed-case inputs with whitespace still match cleanly.
        lower_oid = core.search(self.conn, "  db10233  ")
        mixed_awb = core.search(self.conn, " dL883201 ")
        self.assertEqual(lower_oid["matched_by"], "order_id")
        self.assertEqual(mixed_awb["matched_by"], "awb")
        self.assertEqual([o["order_id"] for o in lower_oid["orders"]], ["DB10233", "DB10231"])
        self.assertEqual([o["order_id"] for o in mixed_awb["orders"]], ["DB10233", "DB10231"])

    def test_search_by_phone_order_id_and_awb_return_same_customer_newest_first(self) -> None:
        by_phone = core.search(self.conn, "+91 98765-00011")
        by_order_id = core.search(self.conn, " db10231 ")
        by_awb = core.search(self.conn, "dl883201")

        self.assertTrue(by_phone["found"])
        self.assertEqual(by_phone["matched_by"], "phone")
        self.assertEqual(by_order_id["matched_by"], "order_id")
        self.assertEqual(by_awb["matched_by"], "awb")

        for result in (by_phone, by_order_id, by_awb):
            self.assertEqual(result["customer"], {"name": "Asha R", "phone": "9876500011"})
            self.assertEqual([o["order_id"] for o in result["orders"]], ["DB10233", "DB10231"])
            self.assertFalse(result["orders"][0]["stale_shipped"])
            self.assertTrue(result["orders"][1]["stale_shipped"])

    def test_latest_order_for_asha_and_t502_customer(self) -> None:
        asha_latest = core.latest_order(self.conn, "9876500011")
        self.assertIsNotNone(asha_latest)
        self.assertEqual(asha_latest["order_id"], "DB10233")
        self.assertEqual(asha_latest["status"], "packed")

        t502 = self.conn.execute(
            "SELECT * FROM tickets WHERE ticket_id = 'T502'"
        ).fetchone()
        meera_latest = core.latest_order(self.conn, t502["customer_phone"])
        self.assertIsNotNone(meera_latest)
        self.assertEqual(meera_latest["order_id"], "DB10234")
        self.assertEqual(meera_latest["status"], "returned")

    def test_stale_shipped_boundaries_and_now_override(self) -> None:
        # Exactly 7 days before DEFAULT_NOW: NOT flagged.
        exact_7d = {
            "order_id": "TEST_EXACT_7D",
            "status": "shipped",
            "created_at": "2026-11-20T12:00:00",
        }
        self.assertFalse(core.is_stale_shipped(exact_7d, core.DEFAULT_NOW))

        # 7 days + 1 minute before DEFAULT_NOW: flagged.
        over_7d_1m = {
            "order_id": "TEST_OVER_7D_1M",
            "status": "shipped",
            "created_at": "2026-11-20T11:59:00",
        }
        self.assertTrue(core.is_stale_shipped(over_7d_1m, core.DEFAULT_NOW))

        # Non-shipped statuses are never stale even if > 7 days old.
        for status in ("packed", "delivered", "returned"):
            self.assertFalse(
                core.is_stale_shipped(
                    {"status": status, "created_at": "2026-11-01T00:00:00"},
                    core.DEFAULT_NOW,
                )
            )

        summary = core.flags_summary(self.conn, core.DEFAULT_NOW)
        stale_ids = {o["order_id"] for o in summary["stale_shipped_orders"]}
        # Dataset has 61 shipped > 7d, 15 shipped == 7d (must not be flagged), non-shipped excluded.
        self.assertEqual(len(stale_ids), 61)
        self.assertTrue(
            all(o["status"] == "shipped" and o["stale_shipped"] for o in summary["stale_shipped_orders"])
        )

        # Earlier --now gives zero stale flags.
        early_summary = core.flags_summary(self.conn, datetime(2026, 10, 1, 0, 0, 0))
        self.assertEqual(early_summary["stale_shipped_orders"], [])

    def test_multi_ticket_flags_and_closed_tickets(self) -> None:
        summary = core.flags_summary(self.conn, core.DEFAULT_NOW)
        multi = {c["customer_phone"]: c for c in summary["multi_ticket_customers"]}

        # X1 (T503, T504) and X2 (T505, T506 open; T507 closed) each have 2 open tickets.
        self.assertEqual(len(multi), 2)
        t503_phone = self.conn.execute(
            "SELECT customer_phone FROM tickets WHERE ticket_id = 'T503'"
        ).fetchone()[0]
        t505_phone = self.conn.execute(
            "SELECT customer_phone FROM tickets WHERE ticket_id = 'T505'"
        ).fetchone()[0]
        t508_phone = self.conn.execute(
            "SELECT customer_phone FROM tickets WHERE ticket_id = 'T508'"
        ).fetchone()[0]

        self.assertIn(t503_phone, multi)
        self.assertIn(t505_phone, multi)
        self.assertEqual(multi[t505_phone]["open_ticket_count"], 2)
        self.assertEqual(multi[t505_phone]["ticket_ids"], ["T505", "T506"])
        # X3 (1 open + 1 closed) must NOT be flagged.
        self.assertNotIn(t508_phone, multi)

        view = core.open_tickets_view(self.conn, core.DEFAULT_NOW)
        view_by_id = {entry["ticket"]["ticket_id"]: entry for entry in view}

        # Closed tickets (T507, T509, X10=T516) never appear in open_tickets_view.
        self.assertEqual(len(view), 13)
        self.assertNotIn("T507", view_by_id)
        self.assertNotIn("T509", view_by_id)
        self.assertNotIn("T516", view_by_id)

        # X1 flags both stale_shipped_latest and multi_open_tickets.
        self.assertTrue(view_by_id["T503"]["flags"]["stale_shipped_latest"])
        self.assertTrue(view_by_id["T503"]["flags"]["multi_open_tickets"])

        # X3 (T508) is not multi-open-flagged.
        self.assertFalse(view_by_id["T508"]["flags"]["multi_open_tickets"])

        # Asha R (T501) has packed latest order DB10233 and other stale-shipped order DB10231.
        self.assertFalse(view_by_id["T501"]["flags"]["stale_shipped_latest"])
        self.assertEqual(
            [o["order_id"] for o in view_by_id["T501"]["other_stale_shipped_orders"]],
            ["DB10231"],
        )

    def test_x4_unknown_phone_and_x7_normalized_join(self) -> None:
        view = core.open_tickets_view(self.conn, core.DEFAULT_NOW)
        view_by_id = {entry["ticket"]["ticket_id"]: entry for entry in view}

        # X4 (T510): unknown phone with no orders.
        x4 = view_by_id["T510"]
        self.assertIsNone(x4["latest_order"])
        self.assertTrue(x4["flags"]["no_orders"])
        self.assertIn("order number", x4["suggested_reply"].lower())
        self.assertIn("Daily Brew support team", x4["suggested_reply"])

        # X7 (T513): "+91 98765-00022" normalized to "9876500022" -> Rohit K / DB10232.
        x7 = view_by_id["T513"]
        self.assertEqual(x7["customer"], {"name": "Rohit K", "phone": "9876500022"})
        self.assertEqual(x7["latest_order"]["order_id"], "DB10232")
        self.assertEqual(x7["latest_order"]["status"], "delivered")

        # X8 (T514): Hinglish ticket resolves to customer and grounded reply.
        x8 = view_by_id["T514"]
        self.assertEqual(x8["ticket"]["message"], "mera order kahan hai?")
        self.assertIsNotNone(x8["latest_order"])
        self.assertIn("Daily Brew support team", x8["suggested_reply"])

        # Clear "not found" result for unmatched search query.
        missing = core.search(self.conn, "DB999999")
        self.assertFalse(missing["found"])
        self.assertIsNone(missing["matched_by"])
        self.assertIsNone(missing["customer"])
        self.assertEqual(missing["orders"], [])
        self.assertIn("No order or customer found", missing["message"])

    def test_suggest_reply_grounding_and_constraints(self) -> None:
        view = core.open_tickets_view(self.conn, core.DEFAULT_NOW)
        view_by_id = {entry["ticket"]["ticket_id"]: entry for entry in view}

        # Packed (X9: T515)
        reply_packed = view_by_id["T515"]["suggested_reply"]
        self.assertIn("1-2 business days", reply_packed)
        self.assertIn("SMS", reply_packed)
        self.assertIn("Daily Brew support team", reply_packed)

        # Fresh shipped (X6: T512)
        reply_fresh_shipped = view_by_id["T512"]["suggested_reply"]
        self.assertIn("3-7 business days", reply_fresh_shipped)
        self.assertNotIn("sorry for the delay", reply_fresh_shipped.lower())

        # Stale shipped (X1: T503): states status, courier, AWB, KB timeframe,
        # and support contact without claiming an investigation or unverified delay.
        x1_order = view_by_id["T503"]["latest_order"]
        reply_stale_shipped = view_by_id["T503"]["suggested_reply"]
        stale_lower = reply_stale_shipped.lower()
        self.assertIn(x1_order["order_id"], reply_stale_shipped)
        self.assertIn("shipped", stale_lower)
        self.assertIn(x1_order["courier"].lower(), stale_lower)
        self.assertIn(x1_order["awb"].lower(), stale_lower)
        self.assertIn("3-7 business days", stale_lower)
        self.assertIn("support team", stale_lower)
        for forbidden in ("checking with", "investigat", "escalat", "delay", "exceeded", "beyond"):
            self.assertNotIn(forbidden, stale_lower)

        # Delivered (X5: T511)
        reply_delivered = view_by_id["T511"]["suggested_reply"]
        self.assertIn("neighbours or building reception", reply_delivered)

        # Returned (T502): does not generalize damaged-item refund policy/timeline.
        reply_returned = view_by_id["T502"]["suggested_reply"]
        returned_lower = reply_returned.lower()
        self.assertIn("DB10234", reply_returned)
        self.assertIn("returned to us", returned_lower)
        self.assertIn("support team", returned_lower)
        for forbidden in (
            "original payment method",
            "5-7 business days",
            "5\u20137 business days",
            "we will refund",
            "refund has been",
            "refund is due",
        ):
            self.assertNotIn(forbidden, returned_lower)

        # Ensure no reply claims an action was already initiated or promises a refund.
        for entry in view:
            reply_lower = entry["suggested_reply"].lower()
            self.assertNotIn("we have initiated", reply_lower)
            self.assertNotIn("we have escalated", reply_lower)
            self.assertNotIn("we are checking", reply_lower)
            self.assertNotIn("checking with", reply_lower)
            self.assertNotIn("refund has been", reply_lower)
            self.assertNotIn("we will refund", reply_lower)
            self.assertTrue(entry["suggested_reply"].startswith("Hi "))
            self.assertTrue(entry["suggested_reply"].endswith("Daily Brew support team"))

    def test_sql_injection_query_is_harmless(self) -> None:
        for payload in ("' OR '1'='1", "DB10231' OR 1=1 --", "'; DROP TABLE orders; --"):
            res = core.search(self.conn, payload)
            self.assertFalse(res["found"])
            self.assertEqual(res["orders"], [])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1000)


if __name__ == "__main__":
    unittest.main()
