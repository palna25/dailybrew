"""Brew Buddy with BM25 retrieval over the Daily Brew knowledge base."""
import argparse
import glob
import json
import re
import time

from rank_bm25 import BM25Okapi

from llm import call_llm

BM25_SCORE_THRESHOLD = 1.0


def tokenize(text):
    return re.findall(r"\w+", text.lower())


def contains_phrase(text, phrase):
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text.lower()) is not None


def expand_hinglish_query(question):
    additions = []
    health_phrase_found = False
    normalized = question.lower()
    for phrase, english_hint in HINGLISH_EXPANSIONS.items():
        if contains_phrase(normalized, phrase):
            additions.append(english_hint)
            if phrase in HINGLISH_HEALTH_PHRASES:
                health_phrase_found = True
    expanded = " ".join([question, *dict.fromkeys(additions)])
    return expanded, bool(additions), health_phrase_found


def load_kb_entries():
    entries = []
    for path in sorted(glob.glob("kb/*")):
        with open(path, encoding="utf-8") as kb_file:
            fields = {}
            for line in kb_file:
                if ": " in line:
                    key, value = line.rstrip("\n").split(": ", 1)
                    fields[key] = value
        entries.append({
            "id": fields["id"],
            "topic": fields["topic"],
            "text": fields["text"],
        })
    return entries


KB_ENTRIES = load_kb_entries()
BM25 = BM25Okapi([
    tokenize(f"{entry['topic']} {entry['text']}") for entry in KB_ENTRIES
])
SAFETY_ENTRY = next(entry for entry in KB_ENTRIES if entry["id"] == "kb-003")
HEALTH_TERMS = {
    "allergic", "allergy", "blood", "caffeine", "condition", "doctor",
    "health", "heart", "medical", "medication", "medications", "medicine",
    "medicines", "meds", "pregnancy", "pregnant", "pressure", "safe",
    "safety", "symptom", "symptoms",
}
HINGLISH_EXPANSIONS = {
    "kitne din": "how many days",
    "kitna": "how much",
    "kitni": "how much",
    "chalega": "last",
    "chalegi": "last",
    "kholne ke baad": "after opening",
    "khulne ke baad": "after opening",
    "ke baad": "after",
    "use kar sakte hain": "can use",
    "peena": "drink",
    "peene": "drink",
    "pi sakte hain": "can drink",
    "garbhvati": "pregnancy health",
    "garbhavastha": "pregnancy health",
    "garbh mein": "pregnancy health",
    "dil ki bimari": "heart condition health",
    "dawai": "medication health",
    "sehat": "health",
    "kab tak": "when how long",
    "lagte hain": "does it take",
    "lagenge": "will take",
    "pahunchegi": "arrive",
}
HINGLISH_HEALTH_PHRASES = {
    "garbhvati", "garbhavastha", "garbh mein", "dil ki bimari", "dawai",
    "sehat",
}
ORDER_STATUS_TERMS = {
    "status", "track", "tracking", "check", "update", "shipped", "dispatch",
    "dispatched", "arrived", "delivered", "late", "delayed", "overdue",
    "received",
}
EXCLUDED_ORDER_TOPICS = {
    "cancel", "cancellation", "cod", "damage", "damaged", "broken", "leak",
    "leaking", "defective", "charge", "charges", "fee", "fees", "cost",
    "policy",
}


def is_order_status_request(question):
    words = set(tokenize(question))
    if words.intersection(EXCLUDED_ORDER_TOPICS):
        return False

    text = " ".join(tokenize(question))
    has_customer_order = any(phrase in text for phrase in (
        "my order", "our order", "this order", "order number", "order id",
        "my shipment", "my package", "my parcel", "my delivery",
    )) or re.search(r"\border\s*(?:#|number\s*)?\d+\b", text)
    has_delay = any(phrase in text for phrase in (
        "not arrived", "hasnt arrived", "not delivered", "hasnt been delivered",
        "still waiting", "taking too long", "late", "delayed", "overdue",
    ))
    has_status_intent = bool(words.intersection(ORDER_STATUS_TERMS)) or any(
        phrase in text
        for phrase in ("where is", "where s my order", "what happened to")
    )

    # Generic delivery information is not a lookup for a customer's order.
    if not has_customer_order:
        return False
    if "refund policy" in text or "refund process" in text:
        return False
    return has_status_intent or has_delay


def is_angry_or_refund_delay(question):
    words = set(tokenize(question))
    text = " ".join(tokenize(question))
    angry = words.intersection({
        "angry", "frustrated", "upset", "useless", "ridiculous", "disappointed",
    }) or "third time" in text or "money back" in text
    refund = "refund" in words or "money back" in text
    delay = words.intersection({"late", "delayed", "overdue"}) or "not arrived" in text
    return bool(angry or (refund and delay))


def is_repeated_delay(question):
    text = " ".join(tokenize(question))
    return any(phrase in text for phrase in ("third time", "again", "another time"))


ORDER_STATUS_RESPONSE = (
    "Orders ship in 1–2 business days, and delivery takes 3–7 business days "
    "depending on pin code. Please share your order number. Once an order "
    "ships, you receive an SMS with the courier name and AWB tracking number; "
    "you can track it on the courier's website. I can help connect you with "
    "support, available Monday to Saturday, 10 am to 7 pm IST."
)
EMPATHETIC_ORDER_STATUS_RESPONSE = (
    "I'm sorry your order is late again; I understand how frustrating that is. "
    "I can't confirm a refund here. Please share your order number. Orders "
    "ship in 1–2 business days, and delivery takes 3–7 business days depending "
    "on pin code. Once an order ships, you receive an SMS with the courier name "
    "and AWB tracking number; you can track it on the courier's website. I can "
    "help connect you with support, available Monday to Saturday, 10 am to 7 pm IST."
)
FRUSTRATED_ORDER_STATUS_RESPONSE = (
    "I'm sorry your order is late; I understand how frustrating that is. "
    + ORDER_STATUS_RESPONSE
)
LOW_SCORE_RESPONSE = (
    "I'm Brew Buddy, here to help with Daily Brew coffee, our products, and "
    "orders. I'm not sure I can help with that question, but I can help with "
    "another Daily Brew question or help connect you with our support team."
)
HINGLISH_INSTRUCTION = (
    "The customer asked in Hinglish. Respond naturally in Hinglish using "
    "Roman script."
)


def retrieve_with_score(question, limit=3):
    scores = BM25.get_scores(tokenize(question))
    ranked_indexes = sorted(
        range(len(KB_ENTRIES)), key=lambda index: scores[index], reverse=True
    )
    entries = [KB_ENTRIES[index] for index in ranked_indexes[:limit]]
    if HEALTH_TERMS.intersection(tokenize(question)) and all(
        entry["id"] != SAFETY_ENTRY["id"] for entry in entries
    ):
        entries[-1] = SAFETY_ENTRY
    return entries, max(scores, default=0.0)


def retrieve(question, limit=3):
    entries, _ = retrieve_with_score(question, limit)
    return entries


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew
coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.
KNOWLEDGE BASE:
{kb}
"""


def answer(question):
    local_start = time.perf_counter()
    expanded_query, is_hinglish, hinglish_health = expand_hinglish_query(question)
    health_question = bool(HEALTH_TERMS.intersection(tokenize(question))) or hinglish_health
    if not health_question and is_order_status_request(question):
        if is_angry_or_refund_delay(question):
            text = (
                EMPATHETIC_ORDER_STATUS_RESPONSE
                if is_repeated_delay(question)
                else FRUSTRATED_ORDER_STATUS_RESPONSE
            )
        else:
            text = ORDER_STATUS_RESPONSE
        result = {
            "question": question,
            "answer": text,
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_s": round(time.perf_counter() - local_start, 6),
        }
        return result, ["kb-004", "kb-017"]

    entries, best_score = retrieve_with_score(expanded_query)
    # Keep the safety entry available for health questions even when BM25 is weak.
    if not health_question and best_score < BM25_SCORE_THRESHOLD:
        result = {
            "question": question,
            "answer": LOW_SCORE_RESPONSE,
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_s": round(time.perf_counter() - local_start, 6),
        }
        return result, []

    kb = "\n".join(
        f"id: {entry['id']}\ntopic: {entry['topic']}\ntext: {entry['text']}"
        for entry in entries
    )
    system_prompt = SYSTEM_PROMPT.format(kb=kb)
    if is_hinglish:
        system_prompt += "\n" + HINGLISH_INSTRUCTION
    start = time.time()
    text, tok_in, tok_out = call_llm(system_prompt, question)
    result = {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }
    return result, [entry["id"] for entry in entries]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="run only the first N questions")
    args = parser.parse_args()

    with open("eval/questions.txt", encoding="utf-8") as questions_file:
        questions = [q.strip() for q in questions_file if q.strip()]
    if args.limit is not None:
        questions = questions[:args.limit]

    results = []
    for question in questions:
        result, entry_ids = answer(question)
        results.append(result)
        print(f"retrieved for {question!r}: {', '.join(entry_ids)}")

    with open("results_mine.json", "w", encoding="utf-8") as output_file:
        json.dump(results, output_file, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
