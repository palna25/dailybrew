"""Compare baseline and Brew Buddy token usage, latency, cost, and grades."""
import csv
import json
import math
import re
import sys
from pathlib import Path


# Published Gemini 3.5 Flash-Lite model-card prices, checked 2026-12-10.
# Source: https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-3-5-Flash-Lite-Model-Card.pdf
INPUT_TOKEN_PRICE_USD_PER_MILLION = 0.30
OUTPUT_TOKEN_PRICE_USD_PER_MILLION = 2.50

# Upstox mid-market snapshot at 10 Dec 2026, 10:00 PM IST.
# Source: https://upstox.com/currency-converter/usd-to-inr/
USD_TO_INR_EXCHANGE_RATE = 92.756130

PRICING_MODEL = "Gemini 3.5 Flash-Lite"
PRICING_CHECKED_DATE = "2026-12-10"

BASELINE_RESULTS_PATH = Path("results_baseline.json")
MINE_RESULTS_PATH = Path("results_mine.json")
GRADES_PATH = Path("eval/grades.csv")
EVAL_QUESTIONS_PATH = Path("eval/questions.txt")

RESULT_FIELDS = {
    "question", "answer", "input_tokens", "output_tokens", "latency_s",
}
GRADE_HEADER_ALIASES = {
    "question_number": {"question_number", "question", "q"},
    "baseline": {"baseline", "baseline_grade", "baseline_good_bad"},
    "mine": {"mine", "mine_grade", "mine_good_bad"},
}


class MeasureError(Exception):
    """Raised when a result or grading file cannot be compared safely."""


def load_results(path):
    try:
        with path.open(encoding="utf-8") as results_file:
            results = json.load(results_file)
    except FileNotFoundError as error:
        raise MeasureError(f"{path} is missing.") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MeasureError(f"{path} is unreadable or invalid JSON: {error}") from error

    if not isinstance(results, list) or not results:
        raise MeasureError(f"{path} must contain a non-empty JSON array of results.")

    for index, result in enumerate(results, 1):
        label = f"{path}, result {index}"
        if not isinstance(result, dict):
            raise MeasureError(f"{label} must be a JSON object.")
        missing = RESULT_FIELDS - result.keys()
        if missing:
            raise MeasureError(f"{label} is missing fields: {', '.join(sorted(missing))}.")
        if not isinstance(result["question"], str) or not result["question"].strip():
            raise MeasureError(f"{label} has an empty or invalid question.")
        if not isinstance(result["answer"], str):
            raise MeasureError(f"{label} has an invalid answer.")
        for field in ("input_tokens", "output_tokens"):
            value = result[field]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise MeasureError(f"{label} has invalid {field}; expected a non-negative integer.")
        latency = result["latency_s"]
        if (isinstance(latency, bool) or not isinstance(latency, (int, float))
                or not math.isfinite(latency) or latency < 0):
            raise MeasureError(f"{label} has invalid latency_s; expected a non-negative number.")
    return results


def validate_question_order(baseline, mine):
    baseline_questions = [result["question"] for result in baseline]
    mine_questions = [result["question"] for result in mine]
    for index, (baseline_question, mine_question) in enumerate(
        zip(baseline_questions, mine_questions), 1
    ):
        if baseline_question != mine_question:
            raise MeasureError(
                f"question mismatch at position {index}: baseline has "
                f"{baseline_question!r}, Brew Buddy has {mine_question!r}."
            )
    if len(baseline_questions) != len(mine_questions):
        raise MeasureError(
            "result files have different question counts "
            f"({len(baseline_questions)} baseline, {len(mine_questions)} Brew Buddy)."
        )


def normalize_header(value):
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def count_eval_questions(path):
    try:
        with path.open(encoding="utf-8") as questions_file:
            count = sum(1 for line in questions_file if line.strip())
    except (OSError, UnicodeDecodeError) as error:
        raise MeasureError(f"cannot read evaluation questions from {path}: {error}") from error
    if count == 0:
        raise MeasureError(f"{path} contains no evaluation questions.")
    return count


def load_grades(path, expected_question_count):
    try:
        with path.open(encoding="utf-8", newline="") as grades_file:
            reader = csv.DictReader(grades_file)
            if not reader.fieldnames:
                raise MeasureError(f"{path} is empty or has no CSV header.")
            normalized_fields = {}
            for field in reader.fieldnames:
                normalized_fields.setdefault(normalize_header(field), []).append(field)

            selected_fields = {}
            for role, aliases in GRADE_HEADER_ALIASES.items():
                matches = [
                    field
                    for alias in aliases
                    for field in normalized_fields.get(alias, [])
                ]
                if len(matches) != 1:
                    raise MeasureError(
                        f"{path} needs one column for {role}; expected headers like "
                        "question_number, baseline, mine."
                    )
                selected_fields[role] = matches[0]

            counts = {
                role: {"good": 0, "bad": 0, "ungraded": 0}
                for role in ("baseline", "mine")
            }
            seen_questions = set()
            row_count = 0
            for row_number, row in enumerate(reader, 2):
                if row.get(None):
                    raise MeasureError(
                        f"{path}, row {row_number} has more values than the CSV header."
                    )
                if not any((value or "").strip() for value in row.values()):
                    continue
                raw_question_number = (row.get(selected_fields["question_number"]) or "").strip()
                try:
                    question_number = int(raw_question_number)
                except ValueError as error:
                    raise MeasureError(
                        f"{path}, row {row_number} has an invalid question number."
                    ) from error
                if question_number < 1:
                    raise MeasureError(
                        f"{path}, row {row_number} question number must be positive."
                    )
                if question_number > expected_question_count:
                    raise MeasureError(
                        f"{path}, row {row_number} question number {question_number} "
                        f"exceeds the {expected_question_count} evaluation questions."
                    )
                if question_number in seen_questions:
                    raise MeasureError(
                        f"{path} has duplicate question number {question_number}."
                    )
                seen_questions.add(question_number)
                row_count += 1

                for role in ("baseline", "mine"):
                    grade = (row.get(selected_fields[role]) or "").strip().lower()
                    if not grade:
                        counts[role]["ungraded"] += 1
                    elif grade in {"good", "bad"}:
                        counts[role][grade] += 1
                    else:
                        raise MeasureError(
                            f"{path}, row {row_number} has invalid {role} grade "
                            f"{grade!r}; expected good, bad, or blank."
                        )
    except FileNotFoundError:
        raise
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise MeasureError(f"{path} is unreadable or invalid CSV: {error}") from error

    if row_count == 0:
        raise MeasureError(f"{path} contains a header but no grade rows.")
    for role_counts in counts.values():
        role_counts["graded"] = role_counts["good"] + role_counts["bad"]
        role_counts["accuracy"] = (
            role_counts["good"] / role_counts["graded"] * 100
            if role_counts["graded"] else None
        )
    missing_questions = sorted(set(range(1, expected_question_count + 1)) - seen_questions)
    return counts, row_count, missing_questions


def summarize(results):
    count = len(results)
    input_average = sum(row["input_tokens"] for row in results) / count
    output_average = sum(row["output_tokens"] for row in results) / count
    latency_average = sum(row["latency_s"] for row in results) / count
    cost_usd_per_1000 = (
        input_average * INPUT_TOKEN_PRICE_USD_PER_MILLION
        + output_average * OUTPUT_TOKEN_PRICE_USD_PER_MILLION
    ) / 1_000_000 * 1_000
    return {
        "avg_input_tokens": input_average,
        "avg_output_tokens": output_average,
        "avg_total_tokens": input_average + output_average,
        "avg_latency_s": latency_average,
        "cost_usd_per_1000": cost_usd_per_1000,
        "cost_inr_per_1000": cost_usd_per_1000 * USD_TO_INR_EXCHANGE_RATE,
    }


def reduction_text(baseline, mine):
    if baseline == 0:
        return "N/A (baseline is zero)"
    reduction = (baseline - mine) / baseline * 100
    return f"{reduction:.1f}%"


def comparison_table(baseline, mine, grades):
    metrics = (
        ("Average input tokens", "avg_input_tokens", ".2f", True),
        ("Average output tokens", "avg_output_tokens", ".2f", True),
        ("Average total tokens", "avg_total_tokens", ".2f", True),
        ("Average latency (s)", "avg_latency_s", ".3f", True),
        ("Estimated cost / 1,000 questions (USD)", "cost_usd_per_1000", ".6f", True),
        ("Estimated cost / 1,000 questions (INR)", "cost_inr_per_1000", ".4f", True),
    )
    lines = [
        "| Metric | Baseline | Brew Buddy | Reduction |",
        "|---|---:|---:|---:|",
    ]
    for label, key, number_format, use_reduction in metrics:
        baseline_value = baseline[key]
        mine_value = mine[key]
        lines.append(
            f"| {label} | {format(baseline_value, number_format)} | "
            f"{format(mine_value, number_format)} | "
            f"{reduction_text(baseline_value, mine_value) if use_reduction else '—'} |"
        )

    if grades is None:
        lines.extend((
            "| Good answers | N/A (grades unavailable) | N/A (grades unavailable) | — |",
            "| Accuracy | N/A (grades unavailable) | N/A (grades unavailable) | — |",
        ))
    else:
        base_grades, mine_grades = grades["baseline"], grades["mine"]
        def grade_cell(summary):
            return f"{summary['good']} / {summary['graded']} graded"

        lines.append(
            f"| Good answers | {grade_cell(base_grades)} | {grade_cell(mine_grades)} | — |"
        )
        base_accuracy, mine_accuracy = base_grades["accuracy"], mine_grades["accuracy"]
        if base_accuracy is None or mine_accuracy is None:
            accuracy_delta = "N/A (no graded answers)"
        else:
            accuracy_delta = f"{mine_accuracy - base_accuracy:+.1f} pp"
        lines.append(
            f"| Accuracy | {format_accuracy(base_accuracy)} | "
            f"{format_accuracy(mine_accuracy)} | {accuracy_delta} |"
        )
    return "\n".join(lines)


def format_accuracy(accuracy):
    return "N/A" if accuracy is None else f"{accuracy:.1f}%"


def report_grade_status(grades, row_count, grade_issue, missing_questions):
    if grade_issue:
        print(f"Manual grades unavailable: {grade_issue}")
        print("Missing grades are not counted as bad answers.")
        return
    missing_baseline = grades["baseline"]["ungraded"]
    missing_mine = grades["mine"]["ungraded"]
    print(
        f"Manual grades loaded: {row_count} question rows; "
        f"baseline graded {grades['baseline']['graded']}, "
        f"Brew Buddy graded {grades['mine']['graded']}."
    )
    if missing_baseline or missing_mine:
        print(
            "Incomplete grade cells were excluded from each accuracy denominator "
            f"(baseline ungraded: {missing_baseline}; Brew Buddy ungraded: {missing_mine})."
        )
    if missing_questions:
        print(
            "Incomplete grade file: no row for question numbers "
            f"{', '.join(map(str, missing_questions))}; these missing grades are not "
            "counted as bad answers."
        )


def main():
    try:
        baseline_results = load_results(BASELINE_RESULTS_PATH)
        mine_results = load_results(MINE_RESULTS_PATH)
    except MeasureError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    grades = None
    grade_issue = None
    grade_row_count = 0
    missing_grade_questions = []
    try:
        expected_question_count = count_eval_questions(EVAL_QUESTIONS_PATH)
        loaded_grades, grade_row_count, missing_grade_questions = load_grades(
            GRADES_PATH, expected_question_count
        )
        grades = loaded_grades
    except FileNotFoundError:
        grade_issue = f"{GRADES_PATH} is missing."
    except MeasureError as error:
        grade_issue = str(error)
    report_grade_status(grades, grade_row_count, grade_issue, missing_grade_questions)

    try:
        validate_question_order(baseline_results, mine_results)
    except MeasureError as error:
        print(f"ERROR: cannot compare result files: {error}", file=sys.stderr)
        return 1

    baseline_summary = summarize(baseline_results)
    mine_summary = summarize(mine_results)
    print(f"Compared {len(baseline_results)} results in the same question order.")
    print(
        f"Cost basis: published {PRICING_MODEL} prices checked {PRICING_CHECKED_DATE}; "
        f"${INPUT_TOKEN_PRICE_USD_PER_MILLION:.2f}/million input and "
        f"${OUTPUT_TOKEN_PRICE_USD_PER_MILLION:.2f}/million output tokens."
    )
    print(
        f"USD/INR: {USD_TO_INR_EXCHANGE_RATE:.6f} mid-market rate (Upstox, "
        "2026-12-10 10:00 PM IST). No unverified numeric pricing constants; "
        "account-specific discounts, free-tier treatment, and taxes are not included."
    )
    print(
        "Cost formula: ((average input tokens x input USD/M) + "
        "(average output tokens x output USD/M)) / 1,000,000 x 1,000; "
        "INR cost = USD cost x USD/INR."
    )
    print("Averages include zero-token local responses. Negative reduction means an increase.")
    print(comparison_table(baseline_summary, mine_summary, grades))
    print(
        "Measurement notes: output token counts include thinking tokens as reported by "
        "llm.py. API retry sleeps are included in latency; local skip latency measures "
        "processing time only."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
