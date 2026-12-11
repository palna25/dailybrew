"""Brew Buddy with BM25 retrieval over the Daily Brew knowledge base."""
import argparse
import glob
import json
import os
import re
import time
from pathlib import Path

from rank_bm25 import BM25Okapi

from llm import call_llm

BM25_SCORE_THRESHOLD = 1.0
PROMOTION_TERMS = {
    "coupon", "coupons", "discount", "discounts", "promo", "promos",
    "promotion", "promotions",
}
PROMOTION_PLURALS = {
    "coupons": "coupon",
    "discounts": "discount",
    "promos": "promo",
    "promotions": "promotion",
}
UNRELATED_PROMOTION_TERMS = {
    "python", "programming", "software", "laptop", "computer", "weather",
    "forecast", "function", "functions", "variable", "algorithm", "bicycle",
    "insurance", "car",
}
PROJECT_ROOT = Path(__file__).resolve().parent
PROTECTED_RESULT_FILENAMES = {
    "results_baseline.json",
    "results_mine.json",
    "results_mine_v2.json",
    "results_heldout_baseline.json",
    "results_heldout_v1.json",
    "results_heldout_v2.json",
}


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


def expand_promotional_query(question):
    """Add narrow offer vocabulary for BM25 without broadening generic 'code'."""
    tokens = tokenize(question)
    token_set = set(tokens)
    if (not token_set.intersection(PROMOTION_TERMS)
            or token_set.intersection(UNRELATED_PROMOTION_TERMS)):
        return question

    additions = [
        PROMOTION_PLURALS[token]
        for token in tokens
        if token in PROMOTION_PLURALS
    ]
    additions.extend(("code", "offer", "off"))
    return " ".join([question, *dict.fromkeys(additions)])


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
    "safety", "symptom", "symptoms", "diabetes", "diabetic", "breastfeeding",
    "nursing", "anxiety", "acidity", "reflux", "ulcer", "insomnia", "sleep",
    "epilepsy", "kidney", "liver", "bp", "hypertension", "cholesterol",
    "baby", "toddler", "child", "children", "kid", "kids", "teen",
    "teenager", "elderly", "stomach",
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
    "mera order": "my order",
    "meri order": "my order",
    "mera parcel": "my parcel",
    "kab aayega": "when will it arrive",
    "kab tak aayega": "when will it arrive",
    "kahan hai": "where is",
    "nahi aaya": "has not arrived",
    "nahi aya": "has not arrived",
    "nahi mila": "not received",
    "abhi tak nahi": "still waiting",
    "kab milega": "when will it arrive",
    "gussa": "angry",
    "pareshan": "frustrated",
}
HINGLISH_HEALTH_PHRASES = {
    "garbhvati", "garbhavastha", "garbh mein", "dil ki bimari", "dawai",
    "sehat",
}
HEALTH_PHRASES = {"year old", "blood thinner", "blood thinners"}
ORDER_STATUS_TERMS = {
    "status", "track", "tracking", "shipped", "dispatch",
    "dispatched", "arrived", "delivered", "late", "delayed", "overdue",
    "received", "arrive", "arrives",
}
ORDER_STATUS_PHRASES = {
    "any update", "update on", "status update", "check status",
    "check the status", "check my order status",
}
EXCLUDED_ORDER_TOPICS = {
    "cancel", "cancellation", "cod", "damage", "damaged", "broken", "leak",
    "leaking", "defective", "charge", "charges", "fee", "fees", "cost",
    "policy", "wrong", "missing", "address", "total", "price", "invoice",
    "change", "modify", "edit", "add", "remove", "replace", "exchange",
    "but", "however", "although",
}


def is_health_question(question):
    words = set(tokenize(question))
    return bool(words.intersection(HEALTH_TERMS)) or any(
        contains_phrase(question, phrase) for phrase in HEALTH_PHRASES
    )


def is_order_status_request(question):
    words = set(tokenize(question))
    if words.intersection(EXCLUDED_ORDER_TOPICS):
        return False

    text = " ".join(tokenize(question))
    has_customer_order = any(contains_phrase(text, phrase) for phrase in (
        "my order", "our order", "this order", "order number", "order id",
        "my shipment", "my package", "my parcel", "my delivery",
    )) or re.search(r"\border\s*(?:#|number\s*)?\d+\b", text)
    has_delay = any(contains_phrase(text, phrase) for phrase in (
        "not arrived", "hasnt arrived", "not delivered", "hasnt been delivered",
        "still waiting", "taking too long", "late", "delayed", "overdue",
    ))
    has_status_intent = bool(words.intersection(ORDER_STATUS_TERMS)) or any(
        contains_phrase(text, phrase)
        for phrase in ORDER_STATUS_PHRASES | {
            "where is", "where s my order", "what happened to",
        }
    )

    # Generic delivery information is not a lookup for a customer's order.
    if not has_customer_order:
        return False
    if (contains_phrase(text, "refund policy")
            or contains_phrase(text, "refund process")):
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
V2_COMPLETENESS_INSTRUCTION = (
    "Give a complete answer. Include every relevant detail from the knowledge base "
    "entries: numbers, temperatures, time limits, conditions, restrictions and next "
    "steps. If the customer describes a problem, start with one short empathetic "
    "sentence. Keep it brief (2-4 short sentences). Do not add any fact that is not "
    "in the knowledge base."
)
HINGLISH_ORDER_STATUS_RESPONSE = (
    "Aapka order number share kijiye. Order 1-2 business days mein ship hota hai "
    "aur delivery pin code ke hisaab se 3-7 business days leti hai. Ship hone par "
    "aapko courier ke naam aur AWB tracking number ke saath SMS milta hai, jisse "
    "aap courier ki website par track kar sakte hain. Support team Monday se Saturday, "
    "subah 10 baje se shaam 7 baje (IST) tak available hai."
)
HINGLISH_ORDER_APOLOGY = "Order delay se hui pareshani ke liye mujhe afsos hai. "


def retrieve_with_score(question, limit=3):
    scores = BM25.get_scores(tokenize(question))
    ranked_indexes = sorted(
        range(len(KB_ENTRIES)), key=lambda index: scores[index], reverse=True
    )
    entries = [KB_ENTRIES[index] for index in ranked_indexes[:limit]]
    if is_health_question(question) and all(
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


def answer(question, variant="v2", query_expansion=False):
    local_start = time.perf_counter()
    expanded_query, is_hinglish, hinglish_health = expand_hinglish_query(question)
    health_question = is_health_question(question) or hinglish_health
    if not health_question and is_order_status_request(expanded_query):
        empathetic = is_angry_or_refund_delay(expanded_query)
        if is_hinglish:
            text = (
                HINGLISH_ORDER_APOLOGY if empathetic else ""
            ) + HINGLISH_ORDER_STATUS_RESPONSE
        elif empathetic:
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

    retrieval_query = expanded_query
    if query_expansion and variant == "v2" and not health_question:
        retrieval_query = expand_promotional_query(expanded_query)
    entries, best_score = retrieve_with_score(retrieval_query)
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
    if variant == "v2":
        system_prompt += "\n" + V2_COMPLETENESS_INSTRUCTION
    text, tok_in, tok_out = call_llm(system_prompt, question)
    result = {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.perf_counter() - local_start, 6),
    }
    return result, [entry["id"] for entry in entries]


def validated_output_path(path):
    output_path = Path(path).resolve()
    output_key = os.path.normcase(str(output_path))
    protected_paths = {
        os.path.normcase(str((PROJECT_ROOT / name).resolve()))
        for name in PROTECTED_RESULT_FILENAMES
    }
    if output_key in protected_paths:
        raise ValueError(f"--out cannot overwrite protected results file: {output_path}")
    return output_path


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="run only the first N questions")
    parser.add_argument("--questions", default="eval/questions.txt", help="question file path")
    parser.add_argument("--out", required=True, help="output JSON path (required)")
    parser.add_argument("--variant", choices=("v1", "v2"), default="v2")
    args = parser.parse_args(argv)
    try:
        output_path = validated_output_path(args.out)
    except ValueError as error:
        parser.error(str(error))

    with open(args.questions, encoding="utf-8") as questions_file:
        questions = [q.strip() for q in questions_file if q.strip()]
    if args.limit is not None:
        questions = questions[:args.limit]

    results = []
    for question in questions:
        result, entry_ids = answer(question, variant=args.variant)
        results.append(result)
        print(f"retrieved for {question!r}: {', '.join(entry_ids)}")

    with open(output_path, "w", encoding="utf-8") as output_file:
        json.dump(results, output_file, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")


if __name__ == "__main__":
    main()
