"""V1/V2 prompt behavior tests; the LLM is always mocked."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brewbuddy


class VariantPromptTests(unittest.TestCase):
    def setUp(self):
        self.call_patch = patch.object(
            brewbuddy, "call_llm", return_value=("mock answer", 1, 2)
        )
        self.mock_call = self.call_patch.start()
        self.addCleanup(self.call_patch.stop)

    def captured_prompt(self, question, variant):
        self.mock_call.reset_mock()
        result, ids = brewbuddy.answer(question, variant=variant)
        self.mock_call.assert_called_once()
        prompt = self.mock_call.call_args.args[0]
        expected_entries = brewbuddy.retrieve(brewbuddy.expand_hinglish_query(question)[0])
        expected_kb = "\n".join(
            f"id: {entry['id']}\ntopic: {entry['topic']}\ntext: {entry['text']}"
            for entry in expected_entries
        )
        return result, ids, prompt, brewbuddy.SYSTEM_PROMPT.format(kb=expected_kb)

    def test_v1_prompt_is_unchanged(self):
        question = "How do I make cold brew at home?"
        _, _, prompt, expected_v1 = self.captured_prompt(question, "v1")
        self.assertEqual(prompt, expected_v1)

    def test_v2_prompt_is_v1_plus_exact_block(self):
        question = "How do I make cold brew at home?"
        _, _, v1_prompt, _ = self.captured_prompt(question, "v1")
        _, _, v2_prompt, _ = self.captured_prompt(question, "v2")
        self.assertEqual(
            v2_prompt,
            v1_prompt + "\n" + brewbuddy.V2_COMPLETENESS_INSTRUCTION,
        )

    def test_v2_instruction_follows_hinglish_instruction(self):
        question = "Cold brew kholne ke baad kitne din chalega?"
        _, _, v1_prompt, _ = self.captured_prompt(question, "v1")
        _, _, v2_prompt, _ = self.captured_prompt(question, "v2")
        expected_v1 = v1_prompt + "\n" + brewbuddy.V2_COMPLETENESS_INSTRUCTION
        self.assertEqual(v2_prompt, expected_v1)
        self.assertLess(
            v2_prompt.index(brewbuddy.HINGLISH_INSTRUCTION),
            v2_prompt.index(brewbuddy.V2_COMPLETENESS_INSTRUCTION),
        )

    def test_local_routes_are_unchanged_and_skip_llm_for_both_variants(self):
        for variant in ("v1", "v2"):
            for question in ("Mera order kahan hai?", "Hello"):
                with self.subTest(variant=variant, question=question):
                    self.mock_call.reset_mock()
                    result, ids = brewbuddy.answer(question, variant=variant)
                    self.mock_call.assert_not_called()
                    self.assertEqual(result["input_tokens"], 0)
                    self.assertEqual(result["output_tokens"], 0)
                    self.assertEqual(result["answer"], brewbuddy.answer(question, variant="v1")[0]["answer"])
                    self.assertEqual(ids, brewbuddy.answer(question, variant="v1")[1])
                    self.mock_call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
