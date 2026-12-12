"""Flask test-client tests for order_tool.app (temporary DBs only)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from order_tool import app as order_app


class TestOrderToolApp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "app_test.db"
        self.flask_app = order_app.create_app(db_path=self.db_path)
        self.flask_app.testing = True
        self.client = self.flask_app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    @staticmethod
    def search_fragment(html: str) -> str:
        return html.split('id="customer-search"', 1)[1].split('id="open-tickets"', 1)[0]

    def test_fresh_temporary_database_is_built_for_dashboard(self) -> None:
        self.assertTrue(self.db_path.exists())
        conn = order_app.core.build_db(self.db_path)
        try:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 1000)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0], 16)
        finally:
            conn.close()

    def test_home_page_shows_now_open_tickets_and_flags(self) -> None:
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)

        self.assertIn("2026-11-27T12:00:00", html)
        self.assertIn("not saved or sent", html.lower())
        self.assertIn('href="#customer-search"', html)
        self.assertIn('href="#open-tickets"', html)
        self.assertIn('href="#operational-flags"', html)
        self.assertIn('aria-label="Operational summary"', html)
        self.assertIn("Open tickets", html)
        self.assertIn("Stale shipped orders", html)
        self.assertIn("Multiple open tickets", html)
        self.assertIn("Copy reply", html)
        self.assertIn("<textarea", html)
        self.assertIn("Multiple open tickets (2)", html)
        self.assertIn("class=\"summary-count\">13</span>", html)
        self.assertIn("class=\"summary-count\">61</span>", html)
        self.assertIn("class=\"summary-count\">2</span>", html)
        self.assertIn("<details class=\"ticket-card\">", html)
        self.assertIn("Search a registered phone number, order ID, or AWB", html)
        self.assertIn("shipment timestamps are unavailable", html)
        self.assertIn("does not fetch live courier updates", html)
        self.assertIn("This draft was not sent", html)
        self.assertIn("Copy was blocked. Select the reply text", html)
        self.assertIn('document.execCommand("copy")', html)
        # Closed ticket X10 (T516) must not appear anywhere on the page.
        self.assertNotIn("T516", html)
        # Flags summary counts: 61 stale shipped orders, 2 multi-ticket customers.
        self.assertIn("Shipped orders older than 7 days by creation time", html)
        self.assertIn("Customers with more than one open ticket", html)
        self.assertIn("T503, T504", html)
        self.assertIn("T505, T506", html)

    def test_empty_ticket_and_flag_states_are_clear(self) -> None:
        conn = order_app.core.build_db(self.db_path)
        try:
            with conn:
                conn.execute("DELETE FROM tickets")
                conn.execute("DELETE FROM orders")
        finally:
            conn.close()

        empty_app = order_app.create_app(db_path=self.db_path)
        empty_app.testing = True
        html = empty_app.test_client().get("/").get_data(as_text=True)
        self.assertIn("There are no open tickets in this dataset", html)
        self.assertIn("No shipped orders exceed the seven-day creation-age threshold", html)
        self.assertIn("No customer has more than one open ticket", html)

    def test_phone_search_shows_all_orders_newest_first_and_stale_badge(self) -> None:
        resp = self.client.get("/?q=9876500011")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)

        self.assertIn("Asha R", html)
        self.assertIn("9876500011", html)
        self.assertIn("Matched by: phone", html)
        self.assertIn("Stale-shipment review", html)
        self.assertNotIn("not delivered", html.lower())

        # Scope ordering check to the customer search section.
        results_table = self.search_fragment(html).split("Matched by:")[1]
        self.assertLess(results_table.index("DB10233"), results_table.index("DB10231"))
        self.assertIn("Instant Coffee x3", results_table)
        self.assertIn("Cold Brew 6-pack x1", results_table)
        self.assertNotIn("built-in method", results_table)

    def test_order_id_and_awb_search(self) -> None:
        for query, expected_match in (("db10231", "Matched by: order_id"), ("dl883201", "Matched by: awb")):
            with self.subTest(query=query):
                resp = self.client.get(f"/?q={query}")
                self.assertEqual(resp.status_code, 200)
                html = resp.get_data(as_text=True)
                self.assertIn("Asha R", html)
                self.assertIn(expected_match, html)
                results_table = self.search_fragment(html).split("Matched by:")[1]
                self.assertIn("DB10233", results_table)
                self.assertIn("DB10231", results_table)

    def test_unknown_query_shows_clear_not_found_message(self) -> None:
        resp = self.client.get("/?q=UNKNOWN999")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("No order or customer found matching", html)

    def test_search_guidance_and_editable_temporary_reply(self) -> None:
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Enter a phone number, order ID, or AWB", html)
        self.assertIn('id="reply-T501"', html)
        self.assertIn('<textarea id="reply-T501">', html)
        self.assertNotIn('<textarea id="reply-T501" readonly', html)
        self.assertNotIn('<textarea id="reply-T501" disabled', html)
        self.assertIn("Edits are temporary", html)
        self.assertIn("Copied to clipboard. This draft was not sent.", html)

    def test_script_query_is_escaped_by_jinja(self) -> None:
        resp = self.client.get("/?q=%3Cscript%3Ealert(1)%3C%2Fscript%3E")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

    def test_query_over_100_chars_is_rejected(self) -> None:
        long_q = "A" * 101
        resp = self.client.get(f"/?q={long_q}")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Maximum allowed is 100 characters", html)

    def test_early_now_override_clears_stale_flags(self) -> None:
        early_app = order_app.create_app(db_path=self.db_path, now="2026-10-01T00:00:00")
        early_app.testing = True
        resp = early_app.test_client().get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("2026-10-01T00:00:00", html)
        self.assertIn("No shipped orders exceed the seven-day creation-age threshold", html)


if __name__ == "__main__":
    unittest.main()
