"""Measurement and CLI tests using temporary files and mocked LLM calls."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import baseline
import brewbuddy
import measure


def result(question, input_tokens, output_tokens, latency):
    return {
        "question": question,
        "answer": "answer",
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "latency_s": latency,
    }


class MeasureTests(unittest.TestCase):
    def write_json(self, path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def setup_inputs(self, directory, baseline_rows, mine_rows, questions, grades):
        root = Path(directory)
        baseline_path = root / "baseline.json"
        mine_path = root / "mine.json"
        questions_path = root / "questions.txt"
        grades_path = root / "grades.csv"
        self.write_json(baseline_path, baseline_rows)
        self.write_json(mine_path, mine_rows)
        questions_path.write_text("\n".join(questions) + "\n", encoding="utf-8")
        grades_path.write_text(grades, encoding="utf-8")
        return baseline_path, mine_path, questions_path, grades_path

    def test_known_averages_cost_and_zero_token_rows(self):
        baseline_rows = [result("Q1", 10, 2, 0.2), result("Q2", 0, 0, 0.4)]
        summary = measure.summarize(baseline_rows)
        self.assertEqual(summary["avg_input_tokens"], 5)
        self.assertEqual(summary["avg_output_tokens"], 1)
        self.assertAlmostEqual(summary["avg_total_tokens"], 6)
        self.assertAlmostEqual(summary["avg_latency_s"], 0.3)
        expected_usd = (5 * measure.INPUT_TOKEN_PRICE_USD_PER_MILLION
                        + measure.OUTPUT_TOKEN_PRICE_USD_PER_MILLION) / 1_000_000 * 1_000
        self.assertAlmostEqual(summary["cost_usd_per_1000"], expected_usd)
        self.assertAlmostEqual(
            summary["cost_inr_per_1000"], expected_usd * measure.USD_TO_INR_EXCHANGE_RATE
        )

    def test_llm_only_subset_and_routing_counts(self):
        baseline_rows = [
            result("Q1", 10, 2, 0.2), result("Q2", 20, 4, 0.4),
            result("Q3", 100, 10, 1.0),
        ]
        mine_rows = [
            result("Q1", 0, 0, 0.1), result("Q2", 8, 6, 0.3),
            result("Q3", 0, 0, 0.2),
        ]
        table = measure.llm_only_table(baseline_rows, mine_rows, "Old", "New")
        self.assertIn("| Average input tokens | 20.00 | 8.00 |", table)
        self.assertIn("| Average output tokens | 4.00 | 6.00 |", table)
        self.assertIn("2 local zero-token; 1 LLM-answered", table)
        self.assertNotIn("100.00", table)
        empty = measure.llm_only_table(
            baseline_rows, [result(f"Q{i}", 0, 0, 0.0) for i in range(1, 4)],
            "Old", "New",
        )
        self.assertIn("No LLM-answered questions", empty)

    def test_custom_columns_labels_and_extra_grade_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            base, mine, questions, grades = self.setup_inputs(
                directory,
                [result("Q1", 2, 1, 0.2)], [result("Q1", 1, 1, 0.1)],
                ["Q1"],
                "question_number,old_system,variant2,unused\n1,good,bad,good\n",
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = measure.main([
                    "--baseline", str(base), "--mine", str(mine),
                    "--questions", str(questions), "--grades", str(grades),
                    "--baseline-col", "old_system", "--mine-col", "variant2",
                    "--label-baseline", "Legacy", "--label-mine", "V2",
                    "--md",
                ])
            self.assertEqual(code, 0)
            text = output.getvalue()
            self.assertIn("| Metric | Legacy | V2 | Reduction |", text)
            self.assertIn("| Good answers | 1 / 1 graded | 0 / 1 graded |", text)
            self.assertIn("### LLM-answered questions only", text)
            self.assertNotIn("unused", text)

    def test_mismatched_question_lists_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            base, mine, questions, grades = self.setup_inputs(
                directory, [result("Q1", 1, 1, 0.1)],
                [result("Q2", 1, 1, 0.1)], ["Q1"],
                "question_number,baseline,mine\n1,good,good\n",
            )
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                code = measure.main([
                    "--baseline", str(base), "--mine", str(mine),
                    "--questions", str(questions), "--grades", str(grades),
                ])
            self.assertEqual(code, 1)
            self.assertIn("question mismatch", errors.getvalue())

    def test_blank_grades_are_not_counted_as_bad(self):
        summaries = measure.summarize_grades(
            {1: {"baseline": None, "mine": "good"}}, [1], 1
        )
        self.assertEqual(summaries["baseline"]["bad"], 0)
        self.assertEqual(summaries["baseline"]["graded"], 0)
        self.assertEqual(summaries["baseline"]["ungraded"], 1)
        self.assertFalse(summaries["complete"])

    def test_runner_question_and_output_arguments_with_mocked_llm(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            questions = root / "custom.txt"
            questions.write_text("How do I make cold brew?\nSecond question\n", encoding="utf-8")
            baseline_out = root / "baseline-out.json"
            mine_v1_out = root / "mine-v1.json"
            mine_v2_out = root / "mine-v2.json"
            with patch.object(baseline, "load_kb", return_value="mock KB"), patch.object(
                baseline, "call_llm", return_value=("mock answer", 2, 3)
            ):
                baseline.main(["--questions", str(questions), "--out", str(baseline_out), "--limit", "1"])
            with patch.object(brewbuddy, "call_llm", return_value=("mock answer", 2, 3)):
                brewbuddy.main([
                    "--questions", str(questions), "--out", str(mine_v1_out),
                    "--limit", "1", "--variant", "v1",
                ])
                brewbuddy.main([
                    "--questions", str(questions), "--out", str(mine_v2_out),
                    "--limit", "1", "--variant", "v2",
                ])
            base_rows = json.loads(baseline_out.read_text(encoding="utf-8"))
            v1_rows = json.loads(mine_v1_out.read_text(encoding="utf-8"))
            v2_rows = json.loads(mine_v2_out.read_text(encoding="utf-8"))
            self.assertEqual(len(base_rows), 1)
            self.assertEqual(base_rows[0]["question"], "How do I make cold brew?")
            self.assertEqual(v1_rows[0]["answer"], v2_rows[0]["answer"])
            self.assertEqual(v1_rows[0]["input_tokens"], v2_rows[0]["input_tokens"])
            self.assertEqual(v1_rows[0]["output_tokens"], v2_rows[0]["output_tokens"])
            self.assertEqual(v1_rows[0]["question"], v2_rows[0]["question"])


if __name__ == "__main__":
    unittest.main()
