"""Brew Buddy with BM25 retrieval over the Daily Brew knowledge base."""
import argparse
import glob
import json
import re
import time

from rank_bm25 import BM25Okapi

from llm import call_llm


def tokenize(text):
    return re.findall(r"\w+", text.lower())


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


def retrieve(question, limit=3):
    scores = BM25.get_scores(tokenize(question))
    ranked_indexes = sorted(
        range(len(KB_ENTRIES)), key=lambda index: scores[index], reverse=True
    )
    entries = [KB_ENTRIES[index] for index in ranked_indexes[:limit]]
    if HEALTH_TERMS.intersection(tokenize(question)) and all(
        entry["id"] != SAFETY_ENTRY["id"] for entry in entries
    ):
        entries[-1] = SAFETY_ENTRY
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
    entries = retrieve(question)
    kb = "\n".join(
        f"id: {entry['id']}\ntopic: {entry['topic']}\ntext: {entry['text']}"
        for entry in entries
    )
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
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
