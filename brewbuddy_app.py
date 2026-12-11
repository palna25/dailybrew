"""Local demonstration web app for the existing Brew Buddy implementations."""
from pathlib import Path

from flask import Flask, jsonify, render_template, request

import baseline
import brewbuddy
import measure


ROOT = Path(__file__).resolve().parent
VARIANTS = {"baseline", "v1", "v2"}
MAX_QUESTION_LENGTH = 500
KB_TOPICS = {entry["id"]: entry["topic"] for entry in brewbuddy.KB_ENTRIES}

app = Flask(
    __name__,
    template_folder=str(ROOT / "brewbuddy_ui" / "templates"),
    static_folder=str(ROOT / "brewbuddy_ui" / "static"),
)


@app.get("/")
def home():
    return render_template("index.html")


def benchmark_series(results_path, grades_path, question_path, grade_column):
    """Load and summarize one immutable recorded evaluation series."""
    results = measure.load_results(ROOT / results_path)
    questions = measure.load_eval_questions(ROOT / question_path)
    question_numbers, complete = measure.validate_results_against_eval(results, questions)
    grade_role = "baseline" if grade_column == "baseline" else "mine"
    grades, _, _ = measure.load_grades(
        ROOT / grades_path,
        len(questions),
        baseline_col=grade_column if grade_role == "baseline" else "baseline",
        mine_col=grade_column if grade_role == "mine" else "mine",
    )
    grade_summary = measure.summarize_grades(
        grades, question_numbers, len(questions)
    )[grade_role]
    metrics = measure.summarize(results)
    return {
        "questions": len(results),
        "complete": complete,
        "avg_total_tokens": metrics["avg_total_tokens"],
        "avg_latency_s": metrics["avg_latency_s"],
        "cost_inr_per_1000": metrics["cost_inr_per_1000"],
        "good": grade_summary["good"],
        "graded": grade_summary["graded"],
        "accuracy": grade_summary["accuracy"],
    }


def benchmark_data():
    """Read recorded results each time so the panel reflects repository data."""
    original = {
        "baseline": benchmark_series("results_baseline.json", "eval/grades.csv", "eval/questions.txt", "baseline"),
        "v1": benchmark_series("results_mine.json", "eval/grades.csv", "eval/questions.txt", "mine"),
        "v2": benchmark_series("results_mine_v2.json", "eval/grades.csv", "eval/questions.txt", "v2"),
    }
    heldout = {
        "baseline": benchmark_series("results_heldout_baseline.json", "eval/heldout_grades.csv", "eval/heldout_questions.txt", "baseline"),
        "v1": benchmark_series("results_heldout_v1.json", "eval/heldout_grades.csv", "eval/heldout_questions.txt", "mine"),
        "v2": benchmark_series("results_heldout_v2.json", "eval/heldout_grades.csv", "eval/heldout_questions.txt", "v2"),
    }
    return {
        "original": original,
        "heldout": heldout,
        "pricing": {
            "model": measure.PRICING_MODEL,
            "checked_date": measure.PRICING_CHECKED_DATE,
            "input_usd_per_million": measure.INPUT_TOKEN_PRICE_USD_PER_MILLION,
            "output_usd_per_million": measure.OUTPUT_TOKEN_PRICE_USD_PER_MILLION,
            "usd_inr": measure.USD_TO_INR_EXCHANGE_RATE,
        },
    }


@app.get("/api/benchmark")
def get_benchmark():
    try:
        return jsonify(benchmark_data())
    except (OSError, ValueError, measure.MeasureError):
        return jsonify({"error": "Recorded evaluation data is temporarily unavailable."}), 503


@app.post("/api/chat")
def chat():
    if not request.is_json:
        return jsonify({"error": "Please send a valid JSON request."}), 400
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Please send a valid JSON request."}), 400
    question = payload.get("question")
    variant = payload.get("variant")
    if not isinstance(question, str):
        return jsonify({"error": "Enter a question using text."}), 400
    question = question.strip()
    if not question:
        return jsonify({"error": "Please enter a question first."}), 400
    if len(question) > MAX_QUESTION_LENGTH:
        return jsonify({"error": "Please keep your question under 500 characters."}), 400
    if not isinstance(variant, str) or variant not in VARIANTS:
        return jsonify({"error": "Choose Baseline, Optimized V1, or Optimized V2."}), 400

    try:
        if variant == "baseline":
            result = baseline.answer(question)
            entry_ids = [entry["id"] for entry in brewbuddy.KB_ENTRIES]
            source = "gemini"
        else:
            result, entry_ids = brewbuddy.answer(question, variant=variant)
            source = (
                "local"
                if result["input_tokens"] == 0 and result["output_tokens"] == 0
                else "gemini"
            )
    except Exception:
        # Keep provider/network exception details and credentials out of responses.
        return jsonify({"error": "Sorry, Brew Buddy couldn't answer just now. Please try again."}), 502

    input_tokens = result["input_tokens"]
    output_tokens = result["output_tokens"]
    if source == "local":
        cost = 0.0
    else:
        cost = (
            input_tokens * measure.INPUT_TOKEN_PRICE_USD_PER_MILLION
            + output_tokens * measure.OUTPUT_TOKEN_PRICE_USD_PER_MILLION
        ) / 1_000_000 * measure.USD_TO_INR_EXCHANGE_RATE
    return jsonify({
        "answer": result["answer"],
        "variant": variant,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "latency_s": result["latency_s"],
        "source": source,
        "entries": [
            {"id": entry_id, "topic": KB_TOPICS.get(entry_id, "Knowledge base")}
            for entry_id in entry_ids
        ],
        "estimated_cost_inr": cost,
        "baseline_scope": variant == "baseline",
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
