"""Routing regression tests; all LLM calls are replaced with a mock."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brewbuddy


ROOT = Path(__file__).resolve().parents[1]
HINGLISH_ORDER_REPLY = (
    "Aapka order number share kijiye. Order 1-2 business days mein ship hota hai "
    "aur delivery pin code ke hisaab se 3-7 business days leti hai. Ship hone par "
    "aapko courier ke naam aur AWB tracking number ke saath SMS milta hai, jisse "
    "aap courier ki website par track kar sakte hain. Support team Monday se Saturday, "
    "subah 10 baje se shaam 7 baje (IST) tak available hai."
)


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.llm_patch = patch.object(
            brewbuddy, "call_llm", return_value=("LLM_CALLED", 1, 1)
        )
        self.mock_llm = self.llm_patch.start()
        self.addCleanup(self.llm_patch.stop)

    def test_local_order_questions(self):
        questions = (
            "My order hasn't arrived.",
            "Where's my order?",
            "Track my shipment",
            "My order is late. I am angry.",
            "Mera order kab aayega?",
            "Mera order kahan hai?",
            "Mera order abhi tak nahi aaya",
            "Any update on my order?",
            "Can you check the status of my order?",
            "I need an update on my order.",
        )
        for question in questions:
            with self.subTest(question=question):
                self.mock_llm.reset_mock()
                result, ids = brewbuddy.answer(question)
                self.assertEqual(ids, ["kb-004", "kb-017"])
                self.assertEqual(result["input_tokens"], 0)
                self.assertEqual(result["output_tokens"], 0)
                self.mock_llm.assert_not_called()

    def test_generic_hinglish_questions_do_not_become_order_lookups(self):
        questions = (
            "Coffee powder kahan hai?",
            "Naya flavour kab aayega?",
            "Mera refund nahi aaya",
        )
        for question in questions:
            with self.subTest(question=question):
                result, ids = brewbuddy.answer(question)
                is_local_order = (
                    result["input_tokens"] == 0
                    and result["output_tokens"] == 0
                    and ids == ["kb-004", "kb-017"]
                )
                self.assertFalse(is_local_order)

    def test_mixed_or_problem_order_questions_use_llm(self):
        questions = (
            "I received the wrong item in my order",
            "My order arrived but one bottle is missing",
            "Can I add chocolate syrup to my order?",
            "Can I update the delivery address on my order?",
            "How do I check my order total before paying?",
            "My order arrived leaking",
            "Can I cancel my order? I placed it an hour ago.",
            "How much does delivery cost, and is cash on delivery available?",
            "Can I get chocolate with my order?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.mock_llm.reset_mock()
                result, _ = brewbuddy.answer(question)
                self.assertEqual(result["answer"], "LLM_CALLED")
                self.assertEqual(result["input_tokens"], 1)
                self.assertEqual(result["output_tokens"], 1)
                self.mock_llm.assert_called_once()

    def test_health_questions_include_safety_entry(self):
        questions = (
            "I have diabetes, is cold brew okay?",
            "Can my 10 year old drink cold brew?",
            "Is it okay while breastfeeding?",
            "Does coffee cause anxiety?",
            "I have acidity problems, can I drink it?",
            "I take blood thinners, any issue?",
            "Garbhvati mahila coffee pi sakti hai?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.mock_llm.reset_mock()
                _, ids = brewbuddy.answer(question)
                self.assertIn("kb-003", ids)
                self.mock_llm.assert_called_once()

    def test_ordinary_brewing_does_not_force_safety_entry(self):
        _, ids = brewbuddy.answer("How do I make cold brew at home?")
        self.assertNotIn("kb-003", ids)

    def test_hinglish_order_reply_and_english_reply(self):
        hinglish, ids = brewbuddy.answer("Mera order kahan hai?")
        self.assertEqual(ids, ["kb-004", "kb-017"])
        self.assertEqual(hinglish["answer"], HINGLISH_ORDER_REPLY)
        self.mock_llm.assert_not_called()

        angry_hinglish, ids = brewbuddy.answer(
            "Mera order late hai, main bahut pareshan hoon."
        )
        self.assertEqual(ids, ["kb-004", "kb-017"])
        self.assertTrue(angry_hinglish["answer"].startswith(
            "Order delay se hui pareshani ke liye mujhe afsos hai. "
        ))

        english, ids = brewbuddy.answer("My order hasn't arrived.")
        self.assertEqual(ids, ["kb-004", "kb-017"])
        self.assertIn("Orders ship", english["answer"])
        self.assertNotIn("Aapka", english["answer"])

    def test_eval15_matches_committed_snapshot(self):
        with (ROOT / "eval" / "questions.txt").open(encoding="utf-8") as question_file:
            questions = [line.strip() for line in question_file if line.strip()]
        actual = []
        for question in questions:
            result, ids = brewbuddy.answer(question)
            if result["input_tokens"] == 0 and result["output_tokens"] == 0 and ids == [
                "kb-004", "kb-017",
            ]:
                route = "local-order"
            elif result["input_tokens"] == 0 and result["output_tokens"] == 0 and not ids:
                route = "local-lowscore"
            else:
                route = "llm"
            _, hinglish_detected, _ = brewbuddy.expand_hinglish_query(question)
            actual.append({
                "question": question,
                "route": route,
                "retrieved_kb_ids": ids,
                "hinglish_detected": hinglish_detected,
            })
        expected = json.loads(
            (ROOT / "tests" / "snapshot_eval15.json").read_text(encoding="utf-8")
        )
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
