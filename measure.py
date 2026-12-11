"""Compare baseline and Brew Buddy token usage, latency, cost, and grades."""
import argparse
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


def load_eval_questions(path):
    try:
        with path.open(encoding="utf-8") as questions_file:
            questions = [line.strip() for line in questions_file if line.strip()]
    except (OSError, UnicodeDecodeError) as error:
        raise MeasureError(f"cannot read evaluation questions from {path}: {error}") from error
    if not questions:
        raise MeasureError(f"{path} contains no evaluation questions.")
    if len(set(questions)) != len(questions):
        raise MeasureError(f"{path} contains duplicate questions; grade numbers are ambiguous.")
    return questions


def validate_results_against_eval(results, eval_questions):
    question_numbers = []
    next_eval_index = 0
    for result in results:
        question = result["question"]
        while (next_eval_index < len(eval_questions)
               and eval_questions[next_eval_index] != question):
            next_eval_index += 1
        if next_eval_index == len(eval_questions):
            raise MeasureError(
                f"result question {question!r} is not in eval/questions.txt in the correct order."
            )
        question_numbers.append(next_eval_index + 1)
        next_eval_index += 1
    complete = question_numbers == list(range(1, len(eval_questions) + 1))
    return question_numbers, complete


def load_grades(path, expected_question_count, baseline_col="baseline", mine_col="mine"):
    try:
        with path.open(encoding="utf-8", newline="") as grades_file:
            reader = csv.DictReader(grades_file)
            if not reader.fieldnames:
                raise MeasureError(f"{path} is empty or has no CSV header.")
            normalized_fields = {}
            for field in reader.fieldnames:
                normalized_fields.setdefault(normalize_header(field), []).append(field)

            selected_fields = {}
            for role, requested_name in (
                ("baseline", baseline_col), ("mine", mine_col),
            ):
                aliases = GRADE_HEADER_ALIASES[role]
                normalized_name = normalize_header(requested_name)
                default_name = role
                wanted = aliases if normalized_name == default_name else {normalized_name}
                matches = [
                    field for alias in wanted
                    for field in normalized_fields.get(alias, [])
                ]
                if len(matches) != 1:
                    raise MeasureError(
                        f"{path} needs exactly one selected {role} column "
                        f"({requested_name!r})."
                    )
                selected_fields[role] = matches[0]
            question_matches = [
                field
                for alias in GRADE_HEADER_ALIASES["question_number"]
                for field in normalized_fields.get(alias, [])
            ]
            if len(question_matches) != 1:
                raise MeasureError(
                    f"{path} needs one question-number column; expected headers like "
                    "question_number, question, or q."
                )
            selected_fields["question_number"] = question_matches[0]

            grade_rows = {}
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
                if question_number in grade_rows:
                    raise MeasureError(
                        f"{path} has duplicate question number {question_number}."
                    )
                row_count += 1

                grade_rows[question_number] = {}
                for role in ("baseline", "mine"):
                    grade = (row.get(selected_fields[role]) or "").strip().lower()
                    if not grade:
                        grade_rows[question_number][role] = None
                    elif grade in {"good", "bad"}:
                        grade_rows[question_number][role] = grade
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
    missing_questions = sorted(
        set(range(1, expected_question_count + 1)) - set(grade_rows)
    )
    return grade_rows, row_count, missing_questions


def summarize_grades(grade_rows, evaluated_question_numbers, expected_question_count):
    evaluated = set(evaluated_question_numbers)
    summaries = {
        role: {"good": 0, "bad": 0, "ungraded": 0}
        for role in ("baseline", "mine")
    }
    for question_number in evaluated_question_numbers:
        question_grades = grade_rows.get(question_number, {})
        for role in summaries:
            grade = question_grades.get(role)
            if grade in {"good", "bad"}:
                summaries[role][grade] += 1
            else:
                summaries[role]["ungraded"] += 1

    for summary in summaries.values():
        summary["graded"] = summary["good"] + summary["bad"]
        summary["accuracy"] = (
            summary["good"] / summary["graded"] * 100
            if summary["graded"] else None
        )

    all_questions = set(range(1, expected_question_count + 1))
    complete = set(grade_rows) == all_questions and all(
        grade_rows[number].get(role) in {"good", "bad"}
        for number in all_questions
        for role in summaries
    )
    ignored = sum(
        1 for number, row in grade_rows.items()
        if number not in evaluated and any(row.get(role) is not None for role in summaries)
    )
    return {**summaries, "complete": complete, "ignored_unevaluated": ignored}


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


def comparison_table(
    baseline, mine, grades, accuracy_label="Accuracy",
    label_baseline="Baseline", label_mine="Brew Buddy",
):
    metrics = (
        ("Average input tokens", "avg_input_tokens", ".2f", True),
        ("Average output tokens", "avg_output_tokens", ".2f", True),
        ("Average total tokens", "avg_total_tokens", ".2f", True),
        ("Average latency (s)", "avg_latency_s", ".3f", True),
        ("Estimated cost / 1,000 questions (USD)", "cost_usd_per_1000", ".6f", True),
        ("Estimated cost / 1,000 questions (INR)", "cost_inr_per_1000", ".4f", True),
    )
    lines = [
        f"| Metric | {label_baseline} | {label_mine} | Reduction |",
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
            f"| {accuracy_label} | N/A (grades unavailable) | "
            "N/A (grades unavailable) | — |",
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
            f"| {accuracy_label} | {format_accuracy(base_accuracy)} | "
            f"{format_accuracy(mine_accuracy)} | {accuracy_delta} |"
        )
    return "\n".join(lines)


def llm_only_table(baseline_results, mine_results, label_baseline, label_mine):
    selected_indexes = [
        index for index, result in enumerate(mine_results)
        if result["input_tokens"] > 0
    ]
    local_count = sum(
        result["input_tokens"] == 0 and result["output_tokens"] == 0
        for result in mine_results
    )
    llm_count = len(selected_indexes)
    unclassified_count = len(mine_results) - local_count - llm_count
    lines = [
        "| Metric | " + label_baseline + " | " + label_mine + " | Reduction |",
        "|---|---:|---:|---:|",
    ]
    if not selected_indexes:
        lines.append("| No LLM-answered questions | N/A | N/A | — |")
    else:
        baseline_subset = [baseline_results[index] for index in selected_indexes]
        mine_subset = [mine_results[index] for index in selected_indexes]
        baseline_summary = summarize(baseline_subset)
        mine_summary = summarize(mine_subset)
        for label, key, number_format in (
            ("Average input tokens", "avg_input_tokens", ".2f"),
            ("Average output tokens", "avg_output_tokens", ".2f"),
            ("Average latency (s)", "avg_latency_s", ".3f"),
            ("Estimated cost / 1,000 questions (USD)", "cost_usd_per_1000", ".6f"),
            ("Estimated cost / 1,000 questions (INR)", "cost_inr_per_1000", ".4f"),
        ):
            baseline_value = baseline_summary[key]
            mine_value = mine_summary[key]
            lines.append(
                f"| {label} | {format(baseline_value, number_format)} | "
                f"{format(mine_value, number_format)} | "
                f"{reduction_text(baseline_value, mine_value)} |"
            )
    lines.extend((
        "",
        f"Brew Buddy routing: {local_count} local zero-token; "
        f"{llm_count} LLM-answered; {unclassified_count} other token pattern(s).",
        "Both versions' metrics above use the same question subset: questions "
        "where Brew Buddy recorded more than 0 input tokens.",
    ))
    return "\n".join(lines)


def format_accuracy(accuracy):
    return "N/A" if accuracy is None else f"{accuracy:.1f}%"


def report_grade_status(grades, row_count, grade_issue, evaluated_count,
                        expected_question_count, results_complete):
    if grade_issue:
        print(f"Accuracy is provisional (manual grades unavailable): {grade_issue}")
        print("Missing grades are not counted as bad answers.")
        return
    print(
        f"Manual grades loaded: {row_count} question rows; using grades only for "
        f"the {evaluated_count} questions present in both result files. "
        f"Baseline graded {grades['baseline']['graded']}, "
        f"Brew Buddy graded {grades['mine']['graded']}."
    )
    if grades["ignored_unevaluated"]:
        print(
            f"Ignored grades for {grades['ignored_unevaluated']} question rows not "
            "present in these result files."
        )
    if grades["baseline"]["ungraded"] or grades["mine"]["ungraded"]:
        print(
            "Blank or missing grades were excluded from accuracy denominators "
            f"(baseline ungraded: {grades['baseline']['ungraded']}; "
            f"Brew Buddy ungraded: {grades['mine']['ungraded']})."
        )
    if not results_complete:
        print(
            f"Accuracy is provisional: result files cover {evaluated_count} of "
            f"{expected_question_count} evaluation questions."
        )
    if not grades["complete"]:
        print("Manual grading is incomplete; accuracy is provisional.")
    if results_complete and grades["complete"]:
        print("Final evaluation accuracy is based on all evaluation questions and grades.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default=str(BASELINE_RESULTS_PATH))
    parser.add_argument("--mine", default=str(MINE_RESULTS_PATH))
    parser.add_argument("--questions", default=str(EVAL_QUESTIONS_PATH))
    parser.add_argument("--grades", default=str(GRADES_PATH))
    parser.add_argument("--baseline-col", default="baseline")
    parser.add_argument("--mine-col", default="mine")
    parser.add_argument("--label-baseline", default="Baseline")
    parser.add_argument("--label-mine", default="Brew Buddy")
    parser.add_argument("--md", action="store_true", help="print Markdown tables for a README")
    args = parser.parse_args(argv)
    baseline_path = Path(args.baseline)
    mine_path = Path(args.mine)
    questions_path = Path(args.questions)
    grades_path = Path(args.grades)
    try:
        baseline_results = load_results(baseline_path)
        mine_results = load_results(mine_path)
        eval_questions = load_eval_questions(questions_path)
    except MeasureError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    grade_rows = None
    grade_issue = None
    grade_row_count = 0
    try:
        grade_rows, grade_row_count, _ = load_grades(
            grades_path, len(eval_questions), args.baseline_col, args.mine_col
        )
    except FileNotFoundError:
        grade_issue = f"{grades_path} is missing."
    except MeasureError as error:
        grade_issue = str(error)

    try:
        validate_question_order(baseline_results, mine_results)
        evaluated_question_numbers, results_complete = validate_results_against_eval(
            baseline_results, eval_questions
        )
    except MeasureError as error:
        if grade_issue:
            print(f"Accuracy is provisional (manual grades unavailable): {grade_issue}")
            print("Missing or invalid grades are not counted as bad answers.")
        print(f"ERROR: cannot compare result files: {error}", file=sys.stderr)
        return 1

    grades = (
        summarize_grades(
            grade_rows, evaluated_question_numbers, len(eval_questions)
        )
        if grade_rows is not None else None
    )
    if not args.md:
        report_grade_status(
            grades, grade_row_count, grade_issue, len(evaluated_question_numbers),
            len(eval_questions), results_complete,
        )

    baseline_summary = summarize(baseline_results)
    mine_summary = summarize(mine_results)
    if not args.md:
        print(
            f"Compared {len(baseline_results)} results in the same question order; "
            f"{len(evaluated_question_numbers)} of {len(eval_questions)} evaluation questions."
        )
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
    accuracy_label = (
        "Accuracy"
        if results_complete and grades is not None and grades["complete"]
        else "Provisional accuracy"
    )
    main_table = comparison_table(
        baseline_summary, mine_summary, grades, accuracy_label,
        args.label_baseline, args.label_mine,
    )
    llm_table = llm_only_table(
        baseline_results, mine_results, args.label_baseline, args.label_mine
    )
    if args.md:
        print("### All questions\n")
        print(main_table)
        print("\n### LLM-answered questions only\n")
        print(llm_table)
    else:
        print(main_table)
        print("\nLLM-answered questions only")
        print(llm_table)
        print(
            "Measurement notes: latency covers complete per-question processing and retry "
            "waiting; one-time BM25 initialization at module import is excluded. Output "
            "token counts include thinking tokens as reported by llm.py. Token costs are "
            "estimates from successful API response metadata and may omit potentially "
            "billable failed attempts."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
