"""V1/V2 prompt behavior tests; the LLM is always mocked."""
from pathlib import Path
import contextlib
import io
import json
import sys
import tempfile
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

    def captured_prompt(self, question, variant=None):
        self.mock_call.reset_mock()
        if variant is None:
            result, ids = brewbuddy.answer(question)
        else:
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

    def test_default_answer_uses_v2_and_explicit_v1_remains_available(self):
        question = "How do I make cold brew at home?"
        _, _, default_prompt, _ = self.captured_prompt(question)
        _, _, explicit_v2_prompt, _ = self.captured_prompt(question, "v2")
        self.assertEqual(default_prompt, explicit_v2_prompt)

        _, _, explicit_v1_prompt, expected_v1 = self.captured_prompt(question, "v1")
        self.assertEqual(explicit_v1_prompt, expected_v1)
        self.assertNotIn(brewbuddy.V2_COMPLETENESS_INSTRUCTION, explicit_v1_prompt)

    def test_cli_defaults_to_v2_and_accepts_explicit_v1(self):
        question = "How do I make cold brew at home?"
        with tempfile.TemporaryDirectory() as directory:
            questions_path = Path(directory) / "questions.txt"
            default_out = Path(directory) / "default.json"
            v1_out = Path(directory) / "v1.json"
            questions_path.write_text(question + "\n", encoding="utf-8")

            self.mock_call.reset_mock()
            with contextlib.redirect_stdout(io.StringIO()):
                brewbuddy.main([
                    "--questions", str(questions_path), "--out", str(default_out),
                ])
            default_prompt = self.mock_call.call_args.args[0]
            self.assertIn(brewbuddy.V2_COMPLETENESS_INSTRUCTION, default_prompt)
            self.assertEqual(json.loads(default_out.read_text(encoding="utf-8"))[0]["question"], question)

            self.mock_call.reset_mock()
            with contextlib.redirect_stdout(io.StringIO()):
                brewbuddy.main([
                    "--questions", str(questions_path), "--out", str(v1_out),
                    "--variant", "v1",
                ])
            v1_prompt = self.mock_call.call_args.args[0]
            self.assertNotIn(brewbuddy.V2_COMPLETENESS_INSTRUCTION, v1_prompt)
            self.assertEqual(json.loads(v1_out.read_text(encoding="utf-8"))[0]["question"], question)

    def test_cli_requires_out_before_any_llm_call(self):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as raised:
            brewbuddy.main([])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("--out", errors.getvalue())
        self.mock_call.assert_not_called()

    def test_cli_rejects_protected_outputs_for_relative_and_absolute_paths(self):
        project_root = Path(brewbuddy.__file__).resolve().parent
        protected_names = sorted(brewbuddy.PROTECTED_RESULT_FILENAMES)
        for name in protected_names:
            relative_paths = (name, str(Path("nested") / ".." / name))
            absolute_path = str(project_root / name)
            for output_path in (*relative_paths, absolute_path):
                with self.subTest(output_path=output_path):
                    errors = io.StringIO()
                    self.mock_call.reset_mock()
                    with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as raised:
                        brewbuddy.main(["--out", output_path])
                    self.assertEqual(raised.exception.code, 2)
                    self.assertIn("protected results file", errors.getvalue())
                    self.mock_call.assert_not_called()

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
