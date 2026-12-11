"""Flask UI tests with chatbot/provider calls mocked."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import brewbuddy_app


class BrewBuddyAppTests(unittest.TestCase):
    def setUp(self):
        brewbuddy_app.app.config.update(TESTING=True)
        self.client = brewbuddy_app.app.test_client()

    def post(self, question="How do I make cold brew at home?", variant="v2"):
        return self.client.post("/api/chat", json={"question": question, "variant": variant})

    def test_homepage_renders_branding_and_v2_default(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn("Meet Brew Buddy", page)
        self.assertIn('value="v2" selected', page)
        self.assertIn("each question is answered independently", page)

    def test_routes_baseline_to_full_kb_answer(self):
        result = {
            "answer": "base answer", "input_tokens": 100, "output_tokens": 20,
            "latency_s": 1.25,
        }
        with patch.object(brewbuddy_app.baseline, "answer", return_value=result) as call:
            response = self.post(variant="baseline")
        call.assert_called_once_with("How do I make cold brew at home?")
        data = response.get_json()
        self.assertEqual(data["variant"], "baseline")
        self.assertTrue(data["baseline_scope"])
        self.assertEqual(len(data["entries"]), len(brewbuddy_app.brewbuddy.KB_ENTRIES))
        self.assertEqual(data["total_tokens"], 120)

    def test_routes_v1_and_v2_to_matching_chatbot_variant(self):
        result = {"answer": "optimized", "input_tokens": 11, "output_tokens": 7, "latency_s": .4}
        for selected in ("v1", "v2"):
            with self.subTest(variant=selected), patch.object(
                brewbuddy_app.brewbuddy, "answer", return_value=(result, ["kb-001"])
            ) as call:
                response = self.post(variant=selected)
            call.assert_called_once_with("How do I make cold brew at home?", variant=selected)
            self.assertEqual(response.get_json()["variant"], selected)
            self.assertEqual(response.get_json()["entries"], [{"id": "kb-001", "topic": "storage"}])

    def test_local_response_has_zero_usage_cost_and_actual_entry_metadata(self):
        result = {"answer": "local answer", "input_tokens": 0, "output_tokens": 0, "latency_s": .001}
        with patch.object(
            brewbuddy_app.brewbuddy, "answer", return_value=(result, ["kb-004", "kb-017"])
        ):
            data = self.post("Where is my order?", "v2").get_json()
        self.assertEqual(data["source"], "local")
        self.assertEqual((data["input_tokens"], data["output_tokens"], data["total_tokens"]), (0, 0, 0))
        self.assertEqual(data["estimated_cost_inr"], 0)
        self.assertEqual([entry["id"] for entry in data["entries"]], ["kb-004", "kb-017"])

    def test_llm_response_diagnostics_and_cost_use_recorded_pricing(self):
        result = {"answer": "reply", "input_tokens": 10, "output_tokens": 4, "latency_s": .75}
        with patch.object(brewbuddy_app.brewbuddy, "answer", return_value=(result, ["kb-001"])):
            data = self.post().get_json()
        expected = (
            10 * brewbuddy_app.measure.INPUT_TOKEN_PRICE_USD_PER_MILLION
            + 4 * brewbuddy_app.measure.OUTPUT_TOKEN_PRICE_USD_PER_MILLION
        ) / 1_000_000 * brewbuddy_app.measure.USD_TO_INR_EXCHANGE_RATE
        self.assertEqual(data["source"], "gemini")
        self.assertEqual(data["total_tokens"], 14)
        self.assertEqual(data["latency_s"], .75)
        self.assertAlmostEqual(data["estimated_cost_inr"], expected)

    def test_rejects_invalid_json_question_and_variant_inputs(self):
        self.assertEqual(self.client.post("/api/chat", data="not json").status_code, 400)
        for payload in (
            {"question": "   ", "variant": "v2"},
            {"question": 12, "variant": "v2"},
            {"question": "Question", "variant": "other"},
            {"question": "x" * 501, "variant": "v2"},
        ):
            with self.subTest(payload=payload):
                response = self.client.post("/api/chat", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

    def test_api_failure_is_friendly_and_does_not_leak_exception(self):
        with patch.object(
            brewbuddy_app.brewbuddy, "answer", side_effect=RuntimeError("secret GEMINI_API_KEY detail")
        ):
            response = self.post()
        self.assertEqual(response.status_code, 502)
        body = response.get_data(as_text=True)
        self.assertIn("try again", body)
        self.assertNotIn("secret", body)
        self.assertNotIn("GEMINI_API_KEY", body)

    def test_recorded_benchmark_data_is_available_and_computed_from_files(self):
        response = self.client.get("/api/benchmark")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["original"]["baseline"]["questions"], 15)
        self.assertEqual(data["original"]["baseline"]["good"], 7)
        self.assertEqual(data["original"]["v1"]["good"], 12)
        self.assertEqual(data["original"]["v2"]["good"], 14)
        self.assertAlmostEqual(data["original"]["baseline"]["avg_total_tokens"], 1133.87, places=2)
        self.assertAlmostEqual(data["original"]["v1"]["avg_total_tokens"], 232.27, places=2)
        self.assertAlmostEqual(data["original"]["v2"]["avg_total_tokens"], 283.67, places=2)
        self.assertAlmostEqual(data["original"]["baseline"]["avg_latency_s"], 3.244, places=3)
        self.assertAlmostEqual(data["original"]["v1"]["avg_latency_s"], 1.776, places=3)
        self.assertAlmostEqual(data["original"]["v2"]["avg_latency_s"], .717, places=3)
        self.assertAlmostEqual(data["original"]["baseline"]["cost_inr_per_1000"], 39.0751, places=4)
        self.assertAlmostEqual(data["original"]["v1"]["cost_inr_per_1000"], 13.1021, places=4)
        self.assertAlmostEqual(data["original"]["v2"]["cost_inr_per_1000"], 14.2195, places=4)
        self.assertEqual(data["heldout"]["baseline"]["questions"], 10)
        self.assertEqual(data["heldout"]["baseline"]["good"], 3)
        self.assertEqual(data["heldout"]["v1"]["good"], 5)
        self.assertEqual(data["heldout"]["v2"]["good"], 5)
        self.assertAlmostEqual(data["heldout"]["baseline"]["avg_total_tokens"], 1133.10, places=2)
        self.assertAlmostEqual(data["heldout"]["v1"]["avg_total_tokens"], 265.80, places=2)
        self.assertAlmostEqual(data["heldout"]["v2"]["avg_total_tokens"], 323.90, places=2)
        self.assertAlmostEqual(data["heldout"]["baseline"]["cost_inr_per_1000"], 38.5096, places=4)
        self.assertAlmostEqual(data["heldout"]["v1"]["cost_inr_per_1000"], 15.2528, places=4)
        self.assertAlmostEqual(data["heldout"]["v2"]["cost_inr_per_1000"], 16.6043, places=4)

    def test_chat_output_is_rendered_as_text_not_html(self):
        script = (ROOT / "brewbuddy_ui" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("bubble.textContent = text", script)
        self.assertNotIn("innerHTML", script)
        result = {"answer": "<img src=x onerror=alert(1)>", "input_tokens": 1, "output_tokens": 1, "latency_s": .1}
        with patch.object(brewbuddy_app.brewbuddy, "answer", return_value=(result, [])):
            response = self.post().get_json()
        self.assertEqual(response["answer"], "<img src=x onerror=alert(1)>")


if __name__ == "__main__":
    unittest.main()
