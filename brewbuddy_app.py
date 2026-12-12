"""Local demonstration web app for the existing Brew Buddy implementations."""
from pathlib import Path
import re

from flask import Flask, jsonify, render_template, request

import baseline
import brewbuddy
import measure


ROOT = Path(__file__).resolve().parent
VARIANTS = {"baseline", "v1", "v2"}
MAX_QUESTION_LENGTH = 500
MAX_HISTORY_EXCHANGES = 2
MAX_HISTORY_ANSWER_LENGTH = 1000
KB_TOPICS = {entry["id"]: entry["topic"] for entry in brewbuddy.KB_ENTRIES}
CONTEXT_TOPICS = {
    "cold_brew_preparation": {
        "label": "Cold brew preparation",
        "cue": "cold brew coarse-ground coffee water steep preparation",
    },
    "cold_brew_storage": {
        "label": "Cold brew storage",
        "cue": "cold brew refrigerated storage opened finish within days",
    },
    "coffee_beans_storage": {
        "label": "Coffee beans storage",
        "cue": "coffee beans airtight container sunlight opening storage",
    },
    "instant_coffee_preparation": {
        "label": "Instant coffee preparation",
        "cue": "instant coffee preparation hot water dissolve",
    },
    "caffeine_content": {
        "label": "Caffeine content",
        "cue": "coffee caffeine content amount milligrams",
    },
    "product_information": {
        "label": "Product information",
        "cue": "Daily Brew coffee products ingredients sizes product details",
    },
}
FOLLOW_UP_PATTERNS = (
    r"\bwhat if\b", r"\bwhat about\b", r"\bbefore that\b", r"\bafter that\b",
    r"\bafter opening\b", r"\bis that\b", r"\bdoes that\b", r"\bcan i .*\bit\b",
    r"\bwhat does it\b", r"\bhow long then\b", r"\bhow about\b",
)
ORDER_OR_REFUND_TERMS = {
    "order", "orders", "refund", "refunds", "delivery", "deliveries",
    "shipment", "shipments", "shipped", "tracking", "courier", "awb",
}
EXPLICIT_OTHER_SUBJECTS = {
    "laptop", "computer", "pc", "tablet", "phone", "mobile", "wifi",
    "internet", "weather", "car", "train", "flight", "homework", "coding",
}
NON_SUBJECT_FOLLOW_UPS = {
    "after", "before", "that", "this", "it", "then", "now", "earlier",
    "later", "opening", "opened", "same", "one", "two", "there", "safe",
    "during", "pregnancy",
}

app = Flask(
    __name__,
    template_folder=str(ROOT / "brewbuddy_ui" / "templates"),
    static_folder=str(ROOT / "brewbuddy_ui" / "static"),
)
app.config["MAX_CONTENT_LENGTH"] = 8192


@app.get("/")
def home():
    return render_template("index.html")


def infer_context_topic(text):
    """Map text to one fixed KB topic; never use arbitrary chat text as a cue."""
    normalized = " ".join(brewbuddy.tokenize(text))
    words = set(normalized.split())
    storage = bool(words.intersection({
        "store", "storage", "opened", "opening", "refrigerated", "refrigerate",
        "last", "fresh", "expire", "expires", "keep",
    }))
    if "cold" in words and "brew" in words and storage:
        return "cold_brew_storage"
    if words.intersection({"beans", "bean"}) and storage:
        return "coffee_beans_storage"
    if "instant" in words and words.intersection({
        "coffee", "prepare", "preparation", "make", "brew", "dissolve", "cup",
    }):
        return "instant_coffee_preparation"
    if "caffeine" in words:
        return "caffeine_content"
    if "cold" in words and "brew" in words and words.intersection({
        "make", "brew", "preparation", "prepare", "steep", "ratio", "concentrate",
    }):
        return "cold_brew_preparation"
    if words.intersection({
        "product", "products", "ingredient", "ingredients", "flavour", "flavor",
        "sugar", "price", "prices", "size", "sizes", "contains", "contain",
        "decaf", "hazelnut",
    }):
        return "product_information"
    return None


def has_follow_up_reference(question):
    normalized = " ".join(brewbuddy.tokenize(question))
    return any(re.search(pattern, normalized) for pattern in FOLLOW_UP_PATTERNS) or bool(
        set(normalized.split()).intersection({"it", "that", "those", "they", "then"})
    )


def has_explicit_new_subject(question):
    words = set(brewbuddy.tokenize(question))
    if words.intersection(ORDER_OR_REFUND_TERMS | EXPLICIT_OTHER_SUBJECTS):
        return True
    match = re.search(
        r"\bwhat about\s+(?:my|the|a|an)\s+(\w+)", question.lower()
    )
    return bool(match and match.group(1) not in NON_SUBJECT_FOLLOW_UPS)


def validate_history(history):
    if not isinstance(history, list) or len(history) > MAX_HISTORY_EXCHANGES:
        return False
    for exchange in history:
        if not isinstance(exchange, dict) or set(exchange) != {"question", "answer", "topic"}:
            return False
        if (not isinstance(exchange["question"], str)
                or not exchange["question"].strip()
                or len(exchange["question"]) > MAX_QUESTION_LENGTH):
            return False
        if (not isinstance(exchange["answer"], str)
                or len(exchange["answer"]) > MAX_HISTORY_ANSWER_LENGTH):
            return False
        if (exchange["topic"] is not None
                and (not isinstance(exchange["topic"], str)
                     or exchange["topic"] not in CONTEXT_TOPICS)):
            return False
    return True


def choose_context(question, history, enabled):
    """Return an allowlisted topic only for a clear, non-order follow-up."""
    current_topic = infer_context_topic(question)
    if not enabled or not history:
        return None, current_topic
    if has_explicit_new_subject(question):
        return None, current_topic
    if current_topic:
        # A named subject in this question is enough; do not inherit another topic.
        return None, current_topic
    if not has_follow_up_reference(question):
        return None, current_topic
    selected_topic = history[-1]["topic"]
    if selected_topic not in CONTEXT_TOPICS:
        return None, None
    return selected_topic, selected_topic


def augmented_question(question, topic):
    """Keep the user wording intact and add only a canonical, fixed cue."""
    cue = CONTEXT_TOPICS[topic]["cue"]
    return f"Context topic cue: {cue}\nCurrent question (verbatim): {question}"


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
    requested_conversation = payload.get("conversation_enabled", False)
    if not isinstance(requested_conversation, bool):
        return jsonify({"error": "Conversation mode must be enabled or disabled."}), 400
    history = payload.get("history", [])
    if not validate_history(history):
        return jsonify({"error": "Conversation history is invalid or too large. Please clear the chat and try again."}), 400

    # Baseline remains a full-KB independent-question reference path.
    conversation_enabled = requested_conversation and variant in {"v1", "v2"}
    context_topic, exchange_topic = choose_context(
        question, history, conversation_enabled
    )
    generation_context = [
        {"question": exchange["question"], "answer": exchange["answer"]}
        for exchange in history
        if context_topic and exchange["topic"] == context_topic
    ][-2:]
    if not generation_context:
        context_topic = None
    retrieval_context = CONTEXT_TOPICS[context_topic]["cue"] if context_topic else None

    try:
        if variant == "baseline":
            result = baseline.answer(question)
            entry_ids = [entry["id"] for entry in brewbuddy.KB_ENTRIES]
            source = "gemini"
        else:
            if variant == "v2":
                answer_kwargs = {"variant": "v2", "query_expansion": True}
            else:
                answer_kwargs = {"variant": "v1"}
            if context_topic:
                answer_kwargs.update({
                    "retrieval_context": retrieval_context,
                    "generation_context": generation_context,
                })
            result, entry_ids = brewbuddy.answer(question, **answer_kwargs)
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
        "conversation_enabled": conversation_enabled,
        "context_applied": bool(context_topic and generation_context),
        "context_topic": CONTEXT_TOPICS[context_topic]["label"] if context_topic else None,
        # Browser memory uses this allowlisted value on the next exchange; raw text is never forwarded.
        "exchange_topic": exchange_topic,
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
