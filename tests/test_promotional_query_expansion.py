"""Opt-in BM25 promotional vocabulary matching; provider calls are mocked."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import brewbuddy
import brewbuddy_app


PROMOTION_CASES = {
    "Do you have any discount code right now?": ["kb-012", "kb-004", "kb-008"],
    "Do you have any discount codes?": ["kb-008", "kb-011", "kb-001"],
    "Are there any coupon codes available?": ["kb-003", "kb-015", "kb-013"],
    "Do you have any coupons?": ["kb-008", "kb-011", "kb-001"],
    "Is there any promo code?": ["kb-012", "kb-004", "kb-013"],
    "Are there any offers?": ["kb-012", "kb-003", "kb-015"],
    "BREW15": ["kb-012", "kb-001", "kb-002"],
}

PROMOTION_RESULTS = {
    "Do you have any discount code right now?": ["kb-012", "kb-004", "kb-008"],
    "Do you have any discount codes?": ["kb-012", "kb-004", "kb-008"],
    "Are there any coupon codes available?": ["kb-012", "kb-003", "kb-015"],
    "Do you have any coupons?": ["kb-012", "kb-004", "kb-008"],
    "Is there any promo code?": ["kb-012", "kb-004", "kb-013"],
    "Are there any offers?": ["kb-012", "kb-003", "kb-015"],
    "BREW15": ["kb-012", "kb-001", "kb-002"],
}


class PromotionalExpansionTests(unittest.TestCase):
    def setUp(self):
        self.llm_patch = patch.object(
            brewbuddy, "call_llm", return_value=("Mocked answer", 17, 5)
        )
        self.mock_llm = self.llm_patch.start()
        self.addCleanup(self.llm_patch.stop)

    def test_seven_promotion_diagnostics_improve_top_three_retrieval(self):
        for question, expected_before in PROMOTION_CASES.items():
            with self.subTest(question=question):
                before, before_score = brewbuddy.retrieve_with_score(question)
                result, after_ids = brewbuddy.answer(
                    question, variant="v2", query_expansion=True
                )
                expanded = brewbuddy.expand_promotional_query(question)
                after, after_score = brewbuddy.retrieve_with_score(expanded)
                self.assertEqual([entry["id"] for entry in before], expected_before)
                self.assertEqual(after_ids, PROMOTION_RESULTS[question])
                self.assertEqual([entry["id"] for entry in after], after_ids)
                self.assertIn("kb-012", after_ids)
                self.assertGreater(before_score, brewbuddy.BM25_SCORE_THRESHOLD)
                self.assertGreater(after_score, brewbuddy.BM25_SCORE_THRESHOLD)
                self.assertEqual(len(after_ids), 3)
                self.assertEqual(result["question"], question)
                self.assertEqual(self.mock_llm.call_args.args[1], question)
                self.mock_llm.reset_mock()

    def test_unrelated_queries_and_generic_code_or_offers_are_not_expanded(self):
        questions = (
            "How do I write code in Python?",
            "My laptop says code 500, what does it mean?",
            "What is the weather forecast tomorrow?",
            "How do Python functions work?",
            "How do I repair a bicycle tire?",
            "What discount code is available for car insurance?",
            "What coupon code is available for my laptop?",
            "Are there any offers?",
            "BREW15",
        )
        for question in questions:
            with self.subTest(question=question):
                expanded = brewbuddy.expand_promotional_query(question)
                self.assertEqual(expanded, question)
                before, before_score = brewbuddy.retrieve_with_score(question)
                after, after_score = brewbuddy.retrieve_with_score(expanded)
                self.assertEqual(
                    [entry["id"] for entry in before],
                    [entry["id"] for entry in after],
                )
                self.assertEqual(before_score, after_score)

    def test_expansion_is_opt_in_and_v1_cannot_enable_it(self):
        question = "Do you have any coupons?"
        baseline_ids = [entry["id"] for entry in brewbuddy.retrieve(question)]
        for variant, kwargs in (
            ("v1", {}),
            ("v1", {"query_expansion": True}),
            ("v2", {}),
            ("v2", {"query_expansion": False}),
        ):
            with self.subTest(variant=variant, kwargs=kwargs):
                _, ids = brewbuddy.answer(question, variant=variant, **kwargs)
                self.assertEqual(ids, baseline_ids)
                self.assertNotIn("kb-012", ids)
                self.assertEqual(self.mock_llm.call_args.args[1], question)
                self.mock_llm.reset_mock()

    def test_health_questions_skip_promotion_expansion_and_keep_safety_entry(self):
        question = "Is any discount code safe during pregnancy?"
        with patch.object(
            brewbuddy, "expand_promotional_query", wraps=brewbuddy.expand_promotional_query
        ) as expand:
            result, ids = brewbuddy.answer(question, variant="v2", query_expansion=True)
        expand.assert_not_called()
        self.assertIn("kb-003", ids)
        self.assertEqual(result["question"], question)
        self.assertEqual(self.mock_llm.call_args.args[1], question)

    def test_order_status_routes_before_promotion_expansion(self):
        question = "Where is my order? Do you have any coupon codes?"
        with patch.object(
            brewbuddy, "expand_promotional_query", wraps=brewbuddy.expand_promotional_query
        ) as expand:
            result, ids = brewbuddy.answer(question, variant="v2", query_expansion=True)
        expand.assert_not_called()
        self.mock_llm.assert_not_called()
        self.assertEqual(ids, ["kb-004", "kb-017"])
        self.assertEqual(result["input_tokens"], 0)

    def test_hinglish_instruction_and_original_generation_question_are_preserved(self):
        question = "Do you have any discount code? Cold brew kholne ke baad kitne din chalega?"
        result, _ = brewbuddy.answer(question, variant="v2", query_expansion=True)
        prompt, sent_question = self.mock_llm.call_args.args
        self.assertIn(brewbuddy.HINGLISH_INSTRUCTION, prompt)
        self.assertEqual(sent_question, question)
        self.assertEqual(result["question"], question)

    def test_live_web_v2_enables_expansion_without_a_customer_toggle(self):
        client = brewbuddy_app.app.test_client()
        question = "Do you have any coupons?"
        response = client.post("/api/chat", json={
            "question": question,
            "variant": "v2",
            "conversation_enabled": False,
            "history": [],
        })
        data = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertIn("kb-012", [entry["id"] for entry in data["entries"]])
        self.assertEqual(self.mock_llm.call_args.args[1], question)
        page = client.get("/").get_data(as_text=True)
        self.assertNotIn("promotional vocabulary", page.split('id="variant"')[1].split("</select>")[0])

    def test_existing_conversation_context_is_preserved_with_live_v2_expansion(self):
        client = brewbuddy_app.app.test_client()
        question = "What about after opening?"
        response = client.post("/api/chat", json={
            "question": question,
            "variant": "v2",
            "conversation_enabled": True,
            "history": [{
                "question": "How should I store Daily Brew cold brew?",
                "answer": "Keep it refrigerated.",
                "topic": "cold_brew_storage",
            }],
        })
        data = response.get_json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(data["context_applied"])
        self.assertIn("kb-001", [entry["id"] for entry in data["entries"]])
        self.assertIn(question, self.mock_llm.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
